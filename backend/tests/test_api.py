import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas import ActionType, CollectedInfo, LLMResponse
from backend.session_manager import session_manager
from backend.llm_client import GeminiClient, ProviderError

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_sessions():
    """Ensure in-memory sessions are cleared before each test."""
    session_manager._sessions.clear()


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "configured_provider" in data


@pytest.mark.asyncio
async def test_start_session_success():
    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the exact model or series of your Air Compressor?",
        collected_info=CollectedInfo(),
        confidence=0.1,
    )

    with patch(
        "backend.routes.get_llm_client"
    ) as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        response = client.post(
            "/start",
            json={"equipment_type": "Air Compressor"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "session_id" in data
        assert data["response"]["action"] == "ask_question"
        assert data["response"]["question"] == "What is the exact model or series of your Air Compressor?"

        # Verify session state
        session = session_manager.get_session(data["session_id"])
        assert session is not None
        assert session.question_count == 1
        # Check seed message was sent
        assert session.messages[0]["role"] == "user"
        assert "The user selected Air Compressor" in session.messages[0]["content"]


@pytest.mark.asyncio
async def test_chat_i_dont_know_handling():
    # 1. Start session
    start_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the error code displayed on the unit?",
        collected_info=CollectedInfo(equipment_model="Atlas Copco GA30"),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = start_llm_response
        mock_get_client.return_value = mock_instance

        start_res = client.post(
            "/start",
            json={"equipment_type": "Air Compressor"},
        )
        session_id = start_res.json()["session_id"]

    # 2. User says "I don't know" to error code
    chat_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Understood. Are there any unusual sounds, vibrations, or leaks instead?",
        collected_info=CollectedInfo(
            unknown_fields=["error_code"],
            symptoms=["vibrating loudly"],
        ),
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = chat_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={"session_id": session_id, "message": "I don't know"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        collected = data["response"]["collected_info"]

        # Check unknown_fields contains error_code
        assert "error_code" in collected["unknown_fields"]
        # Check previous model GA30 was merged and NOT lost
        assert collected["equipment_model"] == "Atlas Copco GA30"
        # Check symptom was added
        assert "vibrating loudly" in collected["symptoms"]


@pytest.mark.asyncio
async def test_backend_enforces_escalation_at_eight_questions():
    # Setup session with question_count = 7
    session = session_manager.create_session("VRV Unit")
    session.question_count = 7

    # Mock LLM attempting to ask an 8th question
    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the ambient temperature?",
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Still not cooling"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        # Backend must force action to escalate
        assert data["response"]["action"] == "escalate"
        # No confidence provided in this scenario
        assert "Maximum question limit (8)" in data["response"]["escalation_reason"]
        assert data["response"]["question"] is None


@pytest.mark.asyncio
async def test_backend_enforces_escalation_on_low_confidence_diagnosis():
    session = session_manager.create_session("VRV Unit")

    # Mock LLM attempting to diagnose with confidence 0.45 (< 0.60)
    mock_llm_response = LLMResponse(
        action=ActionType.DIAGNOSE,
        confidence=0.45,
        possible_causes=["Low refrigerant level"],
        troubleshooting_steps=["Check pressure gauges"],
        collected_info={"operating_conditions": "During cooling operation"},
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        chat_res = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "Low pressure alarm"},
        )
        assert chat_res.status_code == 200
        data = chat_res.json()
        # Backend should keep low-confidence diagnosis as is
        assert data["response"]["action"] == "diagnose"
        assert data["response"]["confidence"] == 0.45
        assert data["response"]["escalation_reason"] is None


def test_chat_unknown_session_returns_404():
    res = client.post(
        "/chat",
        json={"session_id": "non-existent-uuid", "message": "Hello"},
    )
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


@pytest.mark.asyncio
async def test_provider_error_returns_502():
    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.side_effect = ProviderError(
            "Gemini API key is not configured.", status_code=502
        )
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/start",
            json={"equipment_type": "Air Compressor"},
        )
        assert res.status_code == 502
        assert "Gemini API key is not configured" in res.json()["detail"]


@pytest.mark.asyncio
async def test_llm_client_invalid_json_retry_mechanism():
    gemini_client = GeminiClient()
    gemini_client.api_key = "dummy_key"
    gemini_client.model = "gemini-3.8-flash"


    # Mock _call_api to return invalid JSON first, then valid JSON on retry
    valid_payload = """
    {
        "action": "ask_question",
        "question": "What is the model?",
        "collected_info": {
            "equipment_model": null,
            "error_code": null,
            "symptoms": [],
            "operating_conditions": null,
            "unknown_fields": []
        },
        "confidence": 0.2,
        "possible_causes": [],
        "troubleshooting_steps": [],
        "safety_warning": null,
        "escalation_reason": null,
        "sources": []
    }
    """
    with patch.object(
        gemini_client, "_call_api", side_effect=["Not Valid JSON at all", valid_payload]
    ) as mock_api:
        response = await gemini_client.generate_response("System prompt", [{"role": "user", "content": "Hi"}])
        assert response.action == ActionType.ASK_QUESTION
        assert response.question == "What is the model?"
        assert mock_api.call_count == 2
