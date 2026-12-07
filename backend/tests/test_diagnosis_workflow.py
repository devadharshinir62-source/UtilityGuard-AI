import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas import ActionType, CollectedInfo, LLMResponse
from backend.session_manager import session_manager
from backend.safety import detect_hazard

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_sessions():
    """Ensure in-memory sessions are cleared before each test."""
    session_manager._sessions.clear()


def test_vibration_is_not_treated_as_catastrophic_safety_lock():
    """Verify that abnormal vibration alone does NOT trigger emergency safety hazard."""
    is_hazard, reason = detect_hazard("higher vibration than usual")
    assert is_hazard is False
    assert reason == ""

    is_hazard, reason = detect_hazard("abnormal vibration and motor hot")
    # Casing/motor hot is a co-occurrence hazard, but pure vibration is not
    is_hazard_pure, _ = detect_hazard("experiencing heavy vibration during operation")
    assert is_hazard_pure is False


def test_severe_hazards_still_trigger_immediate_escalation():
    """Verify smoke, sparks, shocks, and leaks still immediately escalate."""
    for phrase in [
        "there is smoke coming out",
        "sparks flying from motor",
        "burning smell near unit",
        "I got an electric shock",
        "refrigerant leak detected",
    ]:
        is_hazard, reason = detect_hazard(phrase)
        assert is_hazard is True
        assert reason != ""


@pytest.mark.asyncio
async def test_unverified_error_code_preserves_question_and_does_not_invent_meaning():
    """Verify that when an error code like E07 is not verified, the assistant can ask for more information or clarification without inventing false meaning."""
    session = session_manager.create_session("Air Compressor")

    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Error code E07 was not found in verified documentation for this model. Does the display show an error description?",
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code="E07",
            symptoms=["higher vibration than usual"],
        ),
        confidence=0.3,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client, \
         patch("backend.routes.search_client.search_error_code", new_callable=AsyncMock) as mock_search:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance
        mock_search.return_value = []

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "Model is Atlas Copco GA30, error code E07, higher vibration than usual",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        assert data["action"] == "ask_question"
        assert "E07" in data["question"]
        assert data["collected_info"]["error_code"] == "E07"
        assert "higher vibration than usual" in data["collected_info"]["symptoms"]


@pytest.mark.asyncio
async def test_escalation_preserves_possible_causes_and_evidence():
    """Verify that when escalation is recommended, possible causes, sources, and safe steps are preserved."""
    session = session_manager.create_session("Air Compressor")

    mock_llm_response = LLMResponse(
        action=ActionType.ESCALATE,
        escalation_reason="Vibration levels exceed operational threshold and requires vibration analysis by certified technician.",
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code="E07",
            symptoms=["higher vibration than usual"],
        ),
        confidence=0.5,
        possible_causes=["Misaligned drive coupling", "Bearing wear in compressor element"],
        troubleshooting_steps=["Verify mounting bolt tightness visually", "Do not touch rotating shafts or couplings"],
        sources=["https://www.atlascopco.com/manuals/ga30-service.pdf"],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "Vibration is continuing after checking mounting bolts",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        assert data["action"] == "escalate"
        # Preserved potential causes for technician review
        assert len(data["possible_causes"]) == 2
        assert "Misaligned drive coupling" in data["possible_causes"]
        # Preserved safe checks / handoff notes
        assert len(data["troubleshooting_steps"]) == 2
        # Preserved sources
        assert len(data["sources"]) == 1
        # Session state correctly escalated
        assert session.escalated is True


@pytest.mark.asyncio
async def test_unknown_model_error_code_does_not_claim_searched_for_exact_model():
    """Verify that when equipment model is unknown, error code is stated as unverified because model is unknown."""
    session = session_manager.create_session("Air Compressor")

    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question=(
            "The error code E07 could not be verified against model-specific manufacturer documentation "
            "because the equipment model number is unknown. Could you check the unit's nameplate for the exact model number?"
        ),
        collected_info=CollectedInfo(
            equipment_model=None,
            error_code="E07",
            symptoms=["higher vibration than usual"],
            unknown_fields=["equipment_model"],
        ),
        confidence=0.2,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "The error code is E07, model is unknown, and it has higher vibration than usual",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        assert data["action"] == "ask_question"
        assert "model number is unknown" in data["question"]
        assert data["collected_info"]["equipment_model"] is None
        assert data["collected_info"]["error_code"] == "E07"


def test_safety_instructions_do_not_tell_operator_to_depressurize_or_isolate():
    """Verify prompt guidelines strictly state not to instruct operators to isolate or depressurize."""
    from backend.prompts import build_system_prompt
    from backend.schemas import EquipmentType

    prompt = build_system_prompt(EquipmentType.AIR_COMPRESSOR)
    assert "Never instruct the operator to personally confirm depressurization" in prompt
    assert "Never tell the user to touch mounting hardware, bolts, pipes, or components while the equipment is running" in prompt
    assert "Emergency Escalation" in prompt
    assert "Technician Maintenance Escalation" in prompt


@pytest.mark.asyncio
async def test_high_vibration_collects_safe_context_without_premature_emergency():
    """Verify that when high vibration and unverified code are reported, the assistant can ask a safe diagnostic follow-up question instead of immediate emergency lockout."""
    session = session_manager.create_session("Air Compressor")

    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Did the high vibration start suddenly or develop gradually over time, and does it occur continuously or only under load?",
        collected_info=CollectedInfo(
            equipment_model=None,
            error_code="E07",
            symptoms=["high vibration"],
            unknown_fields=["equipment_model"],
        ),
        confidence=0.3,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "The unit is vibrating heavily and showing E07, model is unknown",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        assert data["action"] == "ask_question"
        assert "vibration" in data["question"].lower()
        # Session is not locked in escalation
        assert session.escalated is False


@pytest.mark.asyncio
async def test_session_remains_active_and_allows_followup_after_diagnosis():
    """Verify that after a diagnosis is generated, the session remains active and the user can send follow-up messages."""
    session = session_manager.create_session("Air Compressor")

    initial_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.55,
        possible_causes=["Drive coupling wear", "Unloader valve sticking"],
        troubleshooting_steps=["Check controller runtime logs", "Visually observe unloader valve status"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code=None,
            symptoms=["vibration during startup"],
            operating_conditions="During startup",
        ),
    )

    updated_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.75,
        possible_causes=["Oil foam in sump causing suction cavitation", "Drive coupling wear"],
        troubleshooting_steps=["Check oil sight glass for foaming", "Inspect oil separator element"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code=None,
            symptoms=["vibration during startup", "oil foaming through sight glass"],
            operating_conditions="During normal running",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = initial_diagnosis
        mock_get_client.return_value = mock_instance

        # 1. First turn: returns diagnosis
        res1 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Atlas Copco GA30 has vibration during startup"},
        )
        assert res1.status_code == 200
        assert res1.json()["response"]["action"] == "diagnose"
        assert session.escalated is False

        # 2. Follow-up turn: user provides additional symptom
        mock_instance.generate_response.return_value = updated_diagnosis
        res2 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "I also see oil foaming through sight glass"},
        )
        assert res2.status_code == 200
        data2 = res2.json()["response"]
        assert data2["action"] == "diagnose"
        assert "oil foaming through sight glass" in session.collected_info.symptoms
        assert session.escalated is False


@pytest.mark.asyncio
async def test_new_session_starts_independently():
    """Verify that starting a new session creates an independent session ID and clean state."""
    session1 = session_manager.create_session("Air Compressor")
    session1.collected_info.equipment_model = "Atlas Copco GA30"

    session2 = session_manager.create_session("Air Compressor")
    assert session2.session_id != session1.session_id
    assert session2.collected_info.equipment_model is None
    assert session2.escalated is False


@pytest.mark.asyncio
async def test_severe_hazard_locks_session_even_after_diagnosis():
    """Verify that severe active hazards lock the session and disable further chat processing, even after a diagnosis."""
    session = session_manager.create_session("Air Compressor")

    # Initial diagnosis
    initial_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.6,
        possible_causes=["Filter restriction"],
        troubleshooting_steps=["Check differential pressure indicator"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            symptoms=["high discharge temperature"],
            operating_conditions="During normal running",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = initial_diagnosis
        mock_get_client.return_value = mock_instance

        res1 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "High discharge temp"},
        )
        assert res1.status_code == 200
        assert res1.json()["response"]["action"] == "diagnose"
        assert session.escalated is False

        # User now reports a severe hazard (smoke)
        res2 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Now thick smoke is coming out of the unit!"},
        )
        assert res2.status_code == 200
        data2 = res2.json()["response"]
        assert data2["action"] == "escalate"
        assert session.escalated is True

        # Subsequent attempts are permanently locked
        res3 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Can I reset the circuit breaker?"},
        )
        assert res3.status_code == 200
        data3 = res3.json()["response"]
        assert data3["action"] == "escalate"


def test_sources_citation_rules_in_prompt():
    """Verify system prompt enforces that sources are only included if actually present in search context and not fabricated."""
    from backend.prompts import build_system_prompt
    from backend.schemas import EquipmentType

    prompt = build_system_prompt(EquipmentType.AIR_COMPRESSOR)
    assert "Never invent or fabricate citations, URLs, document titles" in prompt
    assert 'Only include URLs in "sources" if that URL was explicitly present in SEARCH EVIDENCE CONTEXT' in prompt
    assert 'label or cite it as general guidance rather than code verification' in prompt


def test_physical_inspection_restricted_to_technicians():
    """Verify system prompt restricts physical inspection and mounting checks to qualified personnel."""
    from backend.prompts import build_system_prompt
    from backend.schemas import EquipmentType

    prompt = build_system_prompt(EquipmentType.AIR_COMPRESSOR)
    assert "Do NOT instruct operators to perform physical equipment inspections" in prompt
    assert "All physical inspection, mounting hardware checks, and mechanical diagnostics are restricted" in prompt
    assert "safe observations from a safe distance" in prompt


@pytest.mark.asyncio
async def test_zt275_with_unverified_e07_results_in_technician_review():
    """Verify that ZT275 with unverified E07 and startup vibration results in technician review, not emergency."""
    session = session_manager.create_session("Air Compressor")

    mock_llm_response = LLMResponse(
        action=ActionType.ESCALATE,
        escalation_reason=(
            "Error code E07 remains unverified in manufacturer documentation for Atlas Copco ZT275. "
            "Abnormal startup vibration requires qualified technician maintenance review."
        ),
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco ZT275",
            error_code="E07",
            symptoms=["abnormal startup vibration"],
        ),
        confidence=0.45,
        possible_causes=["Drive coupling misalignment", "Bearing wear in compressor element"],
        troubleshooting_steps=[
            "Observe equipment from safe distance without touching hardware",
            "Refer mechanical inspection to qualified maintenance personnel following LOTO",
        ],
        safety_warning="Observe safety protocol. Do not touch moving components or perform electrical isolation.",
        sources=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "The model is Atlas Copco ZT275 with error code E07 and abnormal startup vibration",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        assert data["action"] == "escalate"
        assert "ZT275" in data["escalation_reason"]
        assert "E07" in data["escalation_reason"]
        # Steps do not tell operator to tighten or touch mounting bolts
        for step in data["troubleshooting_steps"]:
            assert "tighten" not in step.lower()
            assert ("touch" not in step.lower()) or ("without touching" in step.lower()) or ("do not touch" in step.lower())
        # Session state correctly recorded
        assert session.escalated is True


@pytest.mark.asyncio
async def test_zt275_unverified_e07_no_symptoms_does_not_escalate():
    """Regression test: ZT275 + unverified E07 with NO symptoms does NOT immediately escalate, but asks a symptom question."""
    session = session_manager.create_session("Air Compressor")

    # Suppose search returned no verified matches and LLM or search results indicated unverified code
    # Even if LLM prematurely attempted escalate due to unverified code, session manager overrides to ask_question
    mock_llm_response = LLMResponse(
        action=ActionType.ESCALATE,
        escalation_reason="Error code E07 was not found in manufacturer documentation for Atlas Copco ZT275.",
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco ZT275",
            error_code="E07",
            symptoms=[],
        ),
        confidence=0.2,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client, \
         patch("backend.routes.search_client.search_error_code", new_callable=AsyncMock) as mock_search:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance
        mock_search.return_value = []

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "Model is Atlas Copco ZT275, error code is E07",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        # Must NOT immediately escalate
        assert data["action"] == "ask_question"
        assert data["question"] is not None
        # Asks symptom-related follow-up question
        assert any(word in data["question"].lower() for word in ["symptom", "sound", "vibration", "temperature"])
        assert session.escalated is False


@pytest.mark.asyncio
async def test_zt275_unverified_e07_with_meaningful_symptoms_produces_preliminary_diagnosis():
    """Regression test: ZT275 + unverified E07 + meaningful symptoms produces preliminary symptom-based diagnosis."""
    session = session_manager.create_session("Air Compressor")
    session.collected_info.equipment_model = "Atlas Copco ZT275"
    session.collected_info.error_code = "E07"

    mock_llm_response = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.5,
        possible_causes=[
            "Drive coupling or element misalignment causing excessive startup oscillation",
            "Drive motor bearing wear during acceleration phase",
            "Compressor unloader valve sticking during startup sequence",
        ],
        troubleshooting_steps=[
            "Observe compressor from a safe distance during startup to note if vibration persists after reaching steady speed",
            "Check the Elektronikon controller display for any secondary status or advisory messages",
            "Log operating hours and schedule qualified maintenance personnel for drive coupling and alignment inspection",
        ],
        evidence_summary="Abnormal startup vibration reported on Atlas Copco ZT275 with unverified code E07. Mechanical alignment or startup loading suspect.",
        evidence_gaps=["Error code E07 could not be verified in official ZT275 technical manuals"],
        safety_warning="Maintain safe clearance from rotating machinery. All physical adjustments and electrical checks must be executed by authorized personnel.",
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco ZT275",
            error_code="E07",
            symptoms=["abnormal startup vibration"],
            operating_conditions="During startup",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session.session_id,
                "message": "The unit exhibits abnormal vibration specifically during startup, but runs quietly once at full speed.",
            },
        )
        assert chat_res.status_code == 200
        data = chat_res.json()["response"]
        # Must produce diagnose action
        assert data["action"] == "diagnose"
        assert data["confidence"] == 0.5
        # Must have ranked probable causes with reasoning
        assert len(data["possible_causes"]) >= 2
        assert any("misalignment" in c.lower() or "bearing" in c.lower() for c in data["possible_causes"])
        # Must have safe troubleshooting steps
        assert len(data["troubleshooting_steps"]) >= 2
        # Must preserve evidence summary and gaps
        assert data["evidence_summary"] is not None
        assert len(data["evidence_gaps"]) >= 1
        # Session is not locked in escalation
        assert session.escalated is False


@pytest.mark.asyncio
async def test_session_remains_active_and_allows_followup_after_diagnosis():
    """Verify that after a diagnosis is generated, the session remains active and the user can send follow-up messages."""
    session = session_manager.create_session("Air Compressor")

    initial_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.55,
        possible_causes=["Drive coupling wear", "Unloader valve sticking"],
        troubleshooting_steps=["Check controller runtime logs", "Visually observe unloader valve status"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code=None,
            symptoms=["vibration during startup"],
            operating_conditions="During startup",
        ),
    )

    updated_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.75,
        possible_causes=["Oil foam in sump causing suction cavitation", "Drive coupling wear"],
        troubleshooting_steps=["Check oil sight glass for foaming", "Inspect oil separator element"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            error_code=None,
            symptoms=["vibration during startup", "oil foaming through sight glass"],
            operating_conditions="During normal running",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = initial_diagnosis
        mock_get_client.return_value = mock_instance

        # 1. First turn: returns diagnosis
        res1 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Atlas Copco GA30 has vibration during startup"},
        )
        assert res1.status_code == 200
        assert res1.json()["response"]["action"] == "diagnose"
        assert session.escalated is False

        # 2. Follow-up turn: user provides additional symptom
        mock_instance.generate_response.return_value = updated_diagnosis
        res2 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "I also see oil foaming through sight glass"},
        )
        assert res2.status_code == 200
        data2 = res2.json()["response"]
        assert data2["action"] == "diagnose"
        assert "oil foaming through sight glass" in session.collected_info.symptoms
        assert session.escalated is False


@pytest.mark.asyncio
async def test_new_session_starts_independently():
    """Verify that starting a new session creates an independent session ID and clean state."""
    session1 = session_manager.create_session("Air Compressor")
    session1.collected_info.equipment_model = "Atlas Copco GA30"

    session2 = session_manager.create_session("Air Compressor")
    assert session2.session_id != session1.session_id
    assert session2.collected_info.equipment_model is None
    assert session2.escalated is False


@pytest.mark.asyncio
async def test_severe_hazard_locks_session_even_after_diagnosis():
    """Verify that severe active hazards lock the session and disable further chat processing, even after a diagnosis."""
    session = session_manager.create_session("Air Compressor")

    # Initial diagnosis
    initial_diagnosis = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.6,
        possible_causes=["Filter restriction"],
        troubleshooting_steps=["Check differential pressure indicator"],
        collected_info=CollectedInfo(
            equipment_model="Atlas Copco GA30",
            symptoms=["high discharge temperature"],
            operating_conditions="During normal running",
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = initial_diagnosis
        mock_get_client.return_value = mock_instance

        res1 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "High discharge temp"},
        )
        assert res1.status_code == 200
        assert res1.json()["response"]["action"] == "diagnose"
        assert session.escalated is False

        # User now reports a severe hazard (smoke)
        res2 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Now thick smoke is coming out of the unit!"},
        )
        assert res2.status_code == 200
        data2 = res2.json()["response"]
        assert data2["action"] == "escalate"
        assert session.escalated is True

        # Subsequent attempts are permanently locked
        res3 = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Can I reset the circuit breaker?"},
        )
        assert res3.status_code == 200
        data3 = res3.json()["response"]
        assert data3["action"] == "escalate"
