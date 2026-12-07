import json
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from backend.knowledge_base import (
    CHILLER_ERROR_CODE_KB_PATH,
    get_chiller_knowledge_context,
    load_chiller_knowledge_base,
)
from backend.main import app
from backend.prompts import build_system_prompt
from backend.safety import detect_hazard
from backend.schemas import (
    ActionType,
    CollectedInfo,
    EquipmentType,
    LLMResponse,
    SupportedLanguage,
)
from backend.search_client import classify_source
from backend.session_manager import session_manager


client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_sessions():
    """Ensure in-memory sessions are cleared before each test."""
    session_manager._sessions.clear()


def test_chiller_enum_and_session_creation():
    """Verify EquipmentType includes Chiller and creates independent Chiller sessions."""
    assert EquipmentType.CHILLER.value == "Chiller"
    session = session_manager.create_session(EquipmentType.CHILLER)
    assert session.equipment_type == EquipmentType.CHILLER
    assert session.language == SupportedLanguage.ENGLISH
    assert session.escalated is False


def test_chiller_system_prompt_covers_workflow_kb_isolation_and_safety():
    """Verify dedicated Chiller system prompt covers telemetry, I don't know, evidence, and safety."""
    prompt = build_system_prompt(EquipmentType.CHILLER, SupportedLanguage.ENGLISH)

    assert "Assigned equipment: Chiller" in prompt
    assert "Only troubleshoot Chiller systems" in prompt
    assert "NEVER apply Air Compressor or Atlas Copco knowledge to a Chiller session" in prompt
    assert "Chilled water inlet and outlet temperatures" in prompt
    assert "Water flow or pressure information" in prompt
    assert "Operating status" in prompt
    assert "I don't know" in prompt
    assert "NEVER invent manufacturer-specific alarm code meanings" in prompt
    assert "Electrical panels and energized equipment" in prompt
    assert "Refrigerant systems and high-pressure circuits" in prompt
    assert "Rotating pumps and condenser/evaporator fans" in prompt
    assert "Hot surfaces and pressurized water lines/vessels" in prompt
    assert "Refrigerant leaks" in prompt
    assert "Lockout/tagout" in prompt or "LOTO" in prompt


def test_chiller_prompt_supports_english_tamil_and_hindi():
    """Verify Chiller system prompt supports English, Tamil, and Hindi."""
    en = build_system_prompt(EquipmentType.CHILLER, SupportedLanguage.ENGLISH)
    ta = build_system_prompt(EquipmentType.CHILLER, SupportedLanguage.TAMIL)
    hi = build_system_prompt(EquipmentType.CHILLER, SupportedLanguage.HINDI)

    assert "Communicate entirely in English" in en
    assert "Tamil (தமிழ்)" in ta
    assert "You MUST communicate entirely in Tamil" in ta
    assert "Hindi (हिन्दी)" in hi
    assert "You MUST communicate entirely in Hindi" in hi


@pytest.mark.asyncio
async def test_chiller_start_session_and_language_persistence():
    """Verify POST /start works for Chiller across English, Tamil, and Hindi."""
    mock_resp = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="உங்கள் சில்லரின் உற்பத்தியாளர் மற்றும் மாதிரி எண் என்ன?",
        collected_info=CollectedInfo(),
        confidence=0.1,
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_resp
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/start",
            json={"equipment_type": "Chiller", "language": "Tamil"},
        )
        assert res.status_code == 200
        data = res.json()
        session = session_manager.get_session(data["session_id"])
        assert session is not None
        assert session.equipment_type == EquipmentType.CHILLER
        assert session.language == SupportedLanguage.TAMIL

        called_prompt = mock_instance.generate_response.call_args[0][0]
        assert "Assigned equipment: Chiller" in called_prompt
        assert "Tamil (தமிழ்)" in called_prompt


@pytest.mark.asyncio
async def test_chiller_information_collection_and_i_dont_know():
    """Verify Chiller chat collects info progressively and preserves 'I don't know' unknown fields."""
    session = session_manager.create_session(EquipmentType.CHILLER)

    step1 = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What alarm or error code is displayed on the chiller controller?",
        collected_info=CollectedInfo(
            equipment_model="Carrier 30XA",
            symptoms=["leaving chilled water temperature rising"],
        ),
    )
    step2 = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Understood. Can you check the chilled water flow status or pressure display if accessible?",
        collected_info=CollectedInfo(
            unknown_fields=["error_code", "chilled_water_inlet_outlet_temp"],
            operating_conditions="Running at part cooling load",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = [step1, step2]
        mock_get_client.return_value = mock_instance

        r1 = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "Carrier 30XA chiller, leaving chilled water temp is rising",
            },
        )
        assert r1.status_code == 200
        assert r1.json()["response"]["collected_info"]["equipment_model"] == "Carrier 30XA"

        r2 = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "I don't know the alarm code or water temperatures, running at part load",
            },
        )
        assert r2.status_code == 200
        ci = r2.json()["response"]["collected_info"]
        assert ci["equipment_model"] == "Carrier 30XA"
        assert "leaving chilled water temperature rising" in ci["symptoms"]
        assert ci["operating_conditions"] == "Running at part cooling load"
        assert "error_code" in ci["unknown_fields"]


def test_chiller_knowledge_base_is_separate_and_has_no_fake_codes():
    """Verify docs/chiller KB starts empty with zero fake alarm codes and supports future JSON."""
    kb = load_chiller_knowledge_base()
    assert CHILLER_ERROR_CODE_KB_PATH.parent.name == "chiller"
    assert kb.get("error_codes") == []
    # Must return None even if querying an Atlas Copco compressor code like E07
    assert get_chiller_knowledge_context(error_code="E07", equipment_model="ZT275") is None


def test_chiller_knowledge_base_future_json_integration(tmp_path):
    """Verify future verified Chiller JSON files in docs/chiller/ load and filter by OEM/model."""
    sample_kb = {
        "metadata": {
            "equipment_type": "Chiller",
            "manufacturer": "Trane",
            "equipment_model": "RTHD",
            "document": "Trane RTHD Service Manual",
        },
        "error_codes": [
            {
                "entry_id": "trane-1",
                "code": "ALM-10",
                "description": "Low evaporator water flow detected",
                "alarm_text": "Evap Water Flow Loss",
                "source_page": "42",
                "possible_causes": ["Chilled water pump stopped", "Flow switch fault"],
                "troubleshooting_steps": ["Check pump status on HMI display"],
                "safety_warnings": ["Do not open pressurized water lines"],
            }
        ],
    }
    kb_file = tmp_path / "trane_rthd.json"
    kb_file.write_text(json.dumps(sample_kb), encoding="utf-8")

    match = get_chiller_knowledge_context(
        error_code="ALM-10",
        equipment_model="Trane RTHD",
        kb_dir=tmp_path,
    )
    assert match is not None
    assert "ALM-10" in match
    assert "Trane RTHD Service Manual" in match

    # Different manufacturer should not match Trane-specific entry
    mismatch = get_chiller_knowledge_context(
        error_code="ALM-10",
        equipment_model="Carrier 30XA",
        kb_dir=tmp_path,
    )
    assert mismatch is None


@pytest.mark.asyncio
async def test_chiller_unknown_alarm_code_and_tavily_evidence_retrieval():
    """Verify Chiller alarm codes trigger Chiller search/KB (never compressor KBs) and don't prematurely escalate."""
    session = session_manager.create_session(EquipmentType.CHILLER)

    first_ai = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Checking alarm code CH-99.",
        collected_info=CollectedInfo(
            equipment_model="York YVAA",
            error_code="CH-99",
        ),
    )
    second_ai = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Alarm code CH-99 has not been verified in official documentation. Are you noticing abnormal noises, temperature changes, or pump alerts?",
        collected_info=CollectedInfo(
            equipment_model="York YVAA",
            error_code="CH-99",
        ),
        evidence_summary="No verified manufacturer documentation confirmed CH-99.",
        evidence_gaps=["Alarm code CH-99 could not be verified for York YVAA"],
    )

    mock_search_results = [
        {
            "title": "York Chiller Guide",
            "url": "https://www.york.com/chiller-guide",
            "content": "General chiller guide",
            "source_classification": "known_manufacturer_domain",
            "relevance": "possibly_relevant",
            "model_match": "no_match",
            "content_type": "service_manual",
        },
        {
            "title": "HVAC Forum",
            "url": "https://exampleforum.com/chiller-ch99",
            "content": "Unverified forum discussion",
            "source_classification": "third_party",
            "relevance": "possibly_relevant",
            "model_match": "unknown",
            "content_type": "forum_post",
        },
    ]

    with patch("backend.routes.get_llm_client") as mock_get_client, \
         patch("backend.routes.get_zt275_knowledge_context") as mock_zt275, \
         patch("backend.routes.get_error_code_knowledge_context") as mock_comp_ec, \
         patch("backend.routes.search_client.search_error_code", new_callable=AsyncMock, return_value=mock_search_results) as mock_search:
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = [first_ai, second_ai]
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "York YVAA chiller showing alarm CH-99",
            },
        )
        assert res.status_code == 200
        data = res.json()["response"]
        assert data["action"] == "ask_question"
        assert session.escalated is False
        assert "CH-99" in data["question"]

        # Must never invoke Air Compressor knowledge bases
        mock_zt275.assert_not_called()
        mock_comp_ec.assert_not_called()

        # Must invoke Tavily search with Chiller context
        mock_search.assert_awaited_once_with(
            equipment_type="Chiller",
            equipment_model="York YVAA",
            error_code="CH-99",
        )

        # Verify search evidence message separated official vs third-party
        evidence_msgs = [
            m["content"] for m in session.messages
            if m["content"].startswith("[SEARCH EVIDENCE CONTEXT]:")
        ]
        assert len(evidence_msgs) == 1
        assert "known_manufacturer_domain_results" in evidence_msgs[0]
        assert "third_party_results" in evidence_msgs[0]


def test_chiller_manufacturer_domains_classified():
    """Verify Chiller manufacturer domains are recognized as known_manufacturer_domain."""
    assert classify_source("https://www.carrier.com/commercial/en/us/products/chillers/") == "known_manufacturer_domain"
    assert classify_source("https://www.trane.com/commercial/north-america/us/en/products-systems/chillers.html") == "known_manufacturer_domain"
    assert classify_source("https://www.york.com/commercial-equipment/chilled-water-systems") == "known_manufacturer_domain"
    assert classify_source("https://random-hvac-blog.example/chiller") == "third_party"


@pytest.mark.parametrize(
    "message",
    [
        "Refrigerant leak detected near the chiller evaporator",
        "Hot water is spraying from the condenser header pipe",
        "Steam leaking from pressurized chiller line",
        "The safety relief valve is blowing off pressure",
        "Exposed live wiring inside the chiller electrical panel",
        "Chiller starter cabinet is smoking and sparking",
        "Condenser fan blade shattered during operation",
    ],
)
def test_chiller_hazards_trigger_detection(message):
    """Verify Chiller-specific hazards are caught by detect_hazard."""
    is_hazard, reason = detect_hazard(message)
    assert is_hazard is True
    assert reason != ""


@pytest.mark.parametrize(
    "message",
    [
        "The chiller is not cooling properly",
        "Chilled water outlet temperature is 14 degrees C",
        "Display shows low water flow alarm",
        "Chiller compressor is not starting",
    ],
)
def test_chiller_normal_symptoms_do_not_trigger_emergency_lock(message):
    """Verify routine Chiller diagnostic observations do not trigger immediate hazard lockout."""
    is_hazard, reason = detect_hazard(message)
    assert is_hazard is False
    assert reason == ""


@pytest.mark.asyncio
async def test_chiller_session_isolation_from_compressor_and_vrv():
    """Verify Chiller sessions remain isolated from Air Compressor and VRV Unit sessions."""
    comp = session_manager.create_session(EquipmentType.AIR_COMPRESSOR, SupportedLanguage.ENGLISH)
    vrv = session_manager.create_session(EquipmentType.VRV_UNIT, SupportedLanguage.HINDI)
    chiller = session_manager.create_session(EquipmentType.CHILLER, SupportedLanguage.TAMIL)

    comp.collected_info.equipment_model = "Atlas Copco ZT275"
    vrv.collected_info.equipment_model = "Daikin VRV-IV"
    chiller.collected_info.equipment_model = "Carrier 30XA"

    assert len({comp.session_id, vrv.session_id, chiller.session_id}) == 3
    assert session_manager.get_session(chiller.session_id).equipment_type == EquipmentType.CHILLER
    assert session_manager.get_session(chiller.session_id).language == SupportedLanguage.TAMIL
    assert session_manager.get_session(comp.session_id).collected_info.equipment_model == "Atlas Copco ZT275"
    assert session_manager.get_session(vrv.session_id).collected_info.equipment_model == "Daikin VRV-IV"


@pytest.mark.asyncio
async def test_chiller_repeated_i_dont_know_prevents_duplicate_questions():
    """Regression: repeated 'I don't know' / 'Not sure' records unknown info and prevents reworded duplicates."""
    start_resp = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the Chiller manufacturer and model number?",
        collected_info=CollectedInfo(),
    )
    # Mock LLM repeatedly attempting to rephrase manufacturer/model or repeat running_status
    dup_reword_mfg = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Can you check the nameplate for the chiller brand and exact model?",
        collected_info=CollectedInfo(),
    )
    dup_running_status = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Is the chiller currently running or stopped?",
        collected_info=CollectedInfo(),
    )
    dup_alarm_active = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Is the alarm still displayed on the chiller controller?",
        collected_info=CollectedInfo(),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = [
            start_resp,
            dup_reword_mfg,
            dup_running_status,
            dup_alarm_active,
        ]
        mock_get_client.return_value = mock_instance

        start_res = client.post("/start", json={"equipment_type": "Chiller"})
        assert start_res.status_code == 200
        session_id = start_res.json()["session_id"]
        q1 = start_res.json()["response"]["question"]

        r2 = client.post("/chat", json={"session_id": session_id, "message": "I don't know"})
        assert r2.status_code == 200
        q2 = r2.json()["response"]["question"]
        assert q2 != q1
        assert "running or stopped" in q2.lower()
        assert "manufacturer_and_model" in r2.json()["response"]["collected_info"]["unknown_fields"]

        r3 = client.post("/chat", json={"session_id": session_id, "message": "Not sure"})
        assert r3.status_code == 200
        q3 = r3.json()["response"]["question"]
        assert q3 not in (q1, q2)
        assert "still displayed" in q3.lower()
        assert "operating_status" in r3.json()["response"]["collected_info"]["unknown_fields"]

        r4 = client.post("/chat", json={"session_id": session_id, "message": "I don't know"})
        assert r4.status_code == 200
        q4 = r4.json()["response"]["question"]
        assert q4 not in (q1, q2, q3)
        assert "water leakage" in q4.lower()

        # Verify state context sent to LLM tracked previously asked questions/topics
        last_messages = mock_instance.generate_response.call_args_list[-1][0][1]
        assert "previously_asked_questions" in last_messages[0]["content"]
        assert "previously_asked_topics" in last_messages[0]["content"]


@pytest.mark.asyncio
async def test_chiller_unknown_alarm_code_2330_missing_manufacturer_model():
    """Regression: unknown alarm code 2330 with missing OEM/model does not invent meaning or escalate prematurely."""
    session = session_manager.create_session(EquipmentType.CHILLER)

    first_ai = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Checking alarm 2330.",
        collected_info=CollectedInfo(
            equipment_model=None,
            error_code="2330",
            unknown_fields=["manufacturer", "equipment_model"],
        ),
    )
    premature_escalate = LLMResponse(
        action=ActionType.ESCALATE,
        escalation_reason="Alarm code 2330 could not be verified because manufacturer and model are unknown.",
        collected_info=CollectedInfo(
            equipment_model=None,
            error_code="2330",
            unknown_fields=["manufacturer", "equipment_model"],
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client, \
         patch("backend.routes.get_zt275_knowledge_context") as mock_zt275, \
         patch("backend.routes.get_error_code_knowledge_context") as mock_comp_ec, \
         patch("backend.routes.search_client.search_error_code", new_callable=AsyncMock, return_value=[]):
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = [first_ai, premature_escalate]
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "Alarm code 2330 is showing, I don't know the manufacturer or model",
            },
        )
        assert res.status_code == 200
        data = res.json()["response"]
        assert data["action"] == "ask_question"
        assert "2330" in data["question"]
        assert "not been verified" in data["question"].lower()
        assert data["collected_info"]["error_code"] == "2330"
        assert data["collected_info"]["equipment_model"] is None
        assert session.escalated is False
        mock_zt275.assert_not_called()
        mock_comp_ec.assert_not_called()


def test_chiller_loto_and_electrical_safety_wording():
    """Regression: Chiller prompt and escalation warning forbid operator isolation and cite DICV LOTO."""
    prompt = build_system_prompt(EquipmentType.CHILLER, SupportedLanguage.ENGLISH)
    assert "Do NOT instruct ordinary plant operators to disconnect electrical supplies" in prompt
    assert "qualified and authorized personnel following approved DICV LOTO procedures" in prompt
    assert "NEVER invent manufacturer-specific alarm code meanings, operating ranges, or fault causes" in prompt

    session = session_manager.create_session(EquipmentType.CHILLER)
    escalate_resp = LLMResponse(
        action=ActionType.ESCALATE,
        escalation_reason="Requires qualified technician inspection for Chiller fault.",
    )
    updated = session_manager.update_session_with_response(session, escalate_resp)
    assert updated.action == ActionType.ESCALATE
    assert updated.safety_warning is not None
    assert "Do not disconnect electrical supplies" in updated.safety_warning
    assert "DICV LOTO procedures" in updated.safety_warning


@pytest.mark.asyncio
async def test_chiller_escalates_after_question_limit_with_repeated_unknowns():
    """Regression: repeated 'I don't know' progresses uniquely and escalates cleanly at question limit (8)."""
    start_resp = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the Chiller manufacturer and model number?",
        collected_info=CollectedInfo(),
    )

    repeated_llm_resp = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the Chiller manufacturer and model number?",
        collected_info=CollectedInfo(),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = [start_resp] + [repeated_llm_resp] * 7
        mock_get_client.return_value = mock_instance

        start_res = client.post("/start", json={"equipment_type": "Chiller"})
        assert start_res.status_code == 200
        session_id = start_res.json()["session_id"]

        seen_questions = [start_res.json()["response"]["question"]]
        final_data = None

        for _ in range(7):
            chat_res = client.post("/chat", json={"session_id": session_id, "message": "I don't know"})
            assert chat_res.status_code == 200
            final_data = chat_res.json()["response"]
            if final_data["action"] == "ask_question":
                assert final_data["question"] not in seen_questions
                seen_questions.append(final_data["question"])

        assert len(seen_questions) == 7
        assert final_data is not None
        assert final_data["action"] == "escalate"
        assert final_data["question"] is None
        assert "Maximum question limit (8)" in final_data["escalation_reason"]
        assert "DICV LOTO procedures" in final_data["safety_warning"]

        session = session_manager.get_session(session_id)
        assert session is not None
        assert session.escalated is True


@pytest.mark.asyncio
async def test_chiller_serious_hazard_escalates_immediately():
    """Regression: serious Chiller hazard never delays escalation."""
    session = session_manager.create_session(EquipmentType.CHILLER)

    res = client.post(
        "/chat",
        json={
            "session_id": session.session_id,
            "message": "There is a refrigerant leak and sparks coming from the electrical panel",
        },
    )
    assert res.status_code == 200
    data = res.json()["response"]
    assert data["action"] == "escalate"
    assert session.escalated is True
