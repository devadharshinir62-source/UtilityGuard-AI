import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas import ActionType, CollectedInfo, LLMResponse
from backend.session_manager import session_manager

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_sessions():
    """Ensure in-memory sessions are cleared before each test."""
    session_manager._sessions.clear()


@pytest.mark.asyncio
async def test_merge_collected_info_user_correction():
    """Verify that when a user provides a correction, the collected info updates correctly."""
    current = CollectedInfo(
        equipment_model="Model A",
        error_code="E-101",
        symptoms=["hissing"],
        unknown_fields=["operating_conditions"],
    )
    incoming = CollectedInfo(
        equipment_model="Model B",  # User corrects model
        error_code="E-102",         # User corrects error code
    )
    merged = session_manager.merge_collected_info(current, incoming)
    assert merged.equipment_model == "Model B"
    assert merged.error_code == "E-102"
    assert "hissing" in merged.symptoms
    assert "operating_conditions" in merged.unknown_fields


@pytest.mark.asyncio
async def test_merge_collected_info_clears_unknown_when_provided():
    """Verify that when a previously unknown field is provided, it is removed from unknown_fields."""
    current = CollectedInfo(
        equipment_model=None,
        unknown_fields=["equipment_model", "error_code"],
    )
    incoming = CollectedInfo(
        equipment_model="Daikin VRV-IV",
    )
    merged = session_manager.merge_collected_info(current, incoming)
    assert merged.equipment_model == "Daikin VRV-IV"
    assert "equipment_model" not in merged.unknown_fields
    assert "error_code" in merged.unknown_fields


@pytest.mark.asyncio
async def test_conversation_context_and_single_question():
    """Verify conversation context is maintained across messages and only one question is asked."""
    # 1. Start session
    start_resp = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="What is the model of your VRV Unit?",
        collected_info=CollectedInfo(),
    )
    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = start_resp
        mock_get_client.return_value = mock_instance

        res1 = client.post("/start", json={"equipment_type": "VRV Unit"})
        assert res1.status_code == 200
        session_id = res1.json()["session_id"]

    # 2. First user reply: provides model and symptom
    chat_resp_1 = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Is there an error code on the control display?",
        collected_info=CollectedInfo(
            equipment_model="VRV-X",
            symptoms=["not cooling"],
        ),
    )
    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = chat_resp_1
        mock_get_client.return_value = mock_instance

        res2 = client.post("/chat", json={"session_id": session_id, "message": "It is VRV-X and not cooling"})
        assert res2.status_code == 200
        data2 = res2.json()
        assert data2["response"]["question"] == "Is there an error code on the control display?"
        assert data2["response"]["collected_info"]["equipment_model"] == "VRV-X"
        assert "not cooling" in data2["response"]["collected_info"]["symptoms"]

    # 3. Second user reply: says "I don't know the error code"
    chat_resp_2 = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="Understood. What are the operating conditions or ambient temperature?",
        collected_info=CollectedInfo(
            unknown_fields=["error_code"],
        ),
    )
    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = chat_resp_2
        mock_get_client.return_value = mock_instance

        res3 = client.post("/chat", json={"session_id": session_id, "message": "I don't know the error code"})
        assert res3.status_code == 200
        data3 = res3.json()
        assert "error_code" in data3["response"]["collected_info"]["unknown_fields"]
        assert data3["response"]["collected_info"]["equipment_model"] == "VRV-X"
        assert "not cooling" in data3["response"]["collected_info"]["symptoms"]

        # Check session history preserved
        session = session_manager.get_session(session_id)
        assert len(session.messages) >= 5
