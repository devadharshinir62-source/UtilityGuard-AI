import pytest
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

from backend.main import app
from backend.schemas import ActionType, CollectedInfo, LLMResponse, SupportedLanguage, EquipmentType
from backend.session_manager import session_manager
from backend.prompts import build_system_prompt

client = TestClient(app)


@pytest.fixture(autouse=True)
def clear_sessions():
    """Ensure in-memory sessions are cleared before each test."""
    session_manager._sessions.clear()


def test_build_system_prompt_language_instructions():
    """Verify system prompts include appropriate language instructions for English, Tamil, and Hindi."""
    prompt_en = build_system_prompt(EquipmentType.AIR_COMPRESSOR, SupportedLanguage.ENGLISH)
    assert "Communicate entirely in English" in prompt_en

    prompt_ta = build_system_prompt(EquipmentType.AIR_COMPRESSOR, SupportedLanguage.TAMIL)
    assert "Tamil (தமிழ்)" in prompt_ta
    assert "You MUST communicate entirely in Tamil" in prompt_ta

    prompt_hi = build_system_prompt(EquipmentType.VRV_UNIT, SupportedLanguage.HINDI)
    assert "Hindi (हिन्दी)" in prompt_hi
    assert "You MUST communicate entirely in Hindi" in prompt_hi


@pytest.mark.asyncio
async def test_start_session_with_language_selection_tamil():
    """Verify that POST /start accepts language selection and persists it in the session."""
    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="வணக்கம்! உங்கள் ஏர் கம்ப்ரஸரின் மாதிரி எண் என்ன?",
        collected_info=CollectedInfo(),
        confidence=0.0,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/start",
            json={"equipment_type": "Air Compressor", "language": "Tamil"},
        )
        assert res.status_code == 200
        data = res.json()
        session_id = data["session_id"]

        session = session_manager.get_session(session_id)
        assert session is not None
        assert session.language == SupportedLanguage.TAMIL

        # Verify system prompt passed to LLM has Tamil instruction
        called_prompt = mock_instance.generate_response.call_args[0][0]
        assert "Tamil (தமிழ்)" in called_prompt


@pytest.mark.asyncio
async def test_start_session_with_language_selection_hindi():
    """Verify that POST /start accepts language selection and persists it in the session for Hindi."""
    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="नमस्ते! आपके उपकरण का मॉडल नंबर क्या है?",
        collected_info=CollectedInfo(),
        confidence=0.0,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/start",
            json={"equipment_type": "VRV Unit", "language": "Hindi"},
        )
        assert res.status_code == 200
        data = res.json()
        session_id = data["session_id"]

        session = session_manager.get_session(session_id)
        assert session is not None
        assert session.language == SupportedLanguage.HINDI

        # Verify system prompt passed to LLM has Hindi instruction
        called_prompt = mock_instance.generate_response.call_args[0][0]
        assert "Hindi (हिन्दी)" in called_prompt


@pytest.mark.asyncio
async def test_language_persistence_across_chat_messages():
    """Verify that the selected language is preserved throughout follow-up chat messages."""
    session = session_manager.create_session(EquipmentType.AIR_COMPRESSOR, language=SupportedLanguage.TAMIL)

    mock_llm_response = LLMResponse(
        action=ActionType.ASK_QUESTION,
        question="பிழை குறியீடு ஏதேனும் உள்ளதா?",
        collected_info=CollectedInfo(equipment_model="Atlas Copco GA30"),
        confidence=0.2,
        possible_causes=[],
        troubleshooting_steps=[],
    )

    with patch("backend.routes.get_llm_client") as mock_get_client:
        mock_instance = AsyncMock()
        mock_instance.generate_response.return_value = mock_llm_response
        mock_get_client.return_value = mock_instance

        res = client.post(
            "/chat",
            json={"session_id": session.session_id, "message": "மாதிரி Atlas Copco GA30"},
        )
        assert res.status_code == 200
        assert session.language == SupportedLanguage.TAMIL

        # Check that the system prompt passed to generate_response in /chat retained Tamil instruction
        called_prompt = mock_instance.generate_response.call_args[0][0]
        assert "Tamil (தமிழ்)" in called_prompt


@pytest.mark.asyncio
async def test_new_session_allows_reselecting_different_language():
    """Verify that starting another session resets language independently."""
    session1 = session_manager.create_session(EquipmentType.AIR_COMPRESSOR, language=SupportedLanguage.TAMIL)
    assert session1.language == SupportedLanguage.TAMIL

    session2 = session_manager.create_session(EquipmentType.AIR_COMPRESSOR, language=SupportedLanguage.ENGLISH)
    assert session2.language == SupportedLanguage.ENGLISH

    session3 = session_manager.create_session(EquipmentType.VRV_UNIT, language=SupportedLanguage.HINDI)
    assert session3.language == SupportedLanguage.HINDI
