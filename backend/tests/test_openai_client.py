import json
import logging
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.config import Settings, settings
from backend.llm_client import (
    ClaudeClient,
    GeminiClient,
    OpenAIClient,
    ProviderError,
    get_llm_client,
)
from backend.main import app
from backend.schemas import ActionType
from backend.session_manager import session_manager


client = TestClient(app)


class FakeAPIError(Exception):
    def __init__(self, code: int):
        super().__init__(f"Fake OpenAI error: {code}")
        self.code = code


class FakeResponse:
    def __init__(self, text: str = "", status_code: int = 200):
        self.text = text
        self.status_code = status_code


def make_openai_envelope(content_dict: dict) -> str:
    return json.dumps(
        {
            "id": "chatcmpl-test-123",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(content_dict, ensure_ascii=False),
                        "refusal": None,
                    },
                    "finish_reason": "stop",
                }
            ],
        },
        ensure_ascii=False,
    )


def make_mock_async_client(mock_post):
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post = mock_post
    return mock_client


@pytest.fixture
def openai_client():
    c = OpenAIClient()
    c.api_key = "sk-test-openai-key-12345"
    c.model = "gpt-4.1-mini"
    return c


@pytest.fixture(autouse=True)
def clear_sessions():
    session_manager._sessions.clear()


def test_settings_reads_openai_env_vars(monkeypatch):
    """Verify Settings reads LLM_PROVIDER, OPENAI_API_KEY, and OPENAI_MODEL from env."""
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env-openai-secret")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4.1-mini")

    loaded = Settings()
    assert loaded.LLM_PROVIDER == "openai"
    assert loaded.OPENAI_API_KEY == "sk-env-openai-secret"
    assert loaded.OPENAI_MODEL == "gpt-4.1-mini"


def test_get_llm_client_selects_openai_and_preserves_other_providers(monkeypatch):
    """Verify get_llm_client selects OpenAIClient for openai while preserving Gemini and Claude."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai")
    assert isinstance(get_llm_client(), OpenAIClient)

    monkeypatch.setattr(settings, "LLM_PROVIDER", "OPENAI")
    assert isinstance(get_llm_client(), OpenAIClient)

    monkeypatch.setattr(settings, "LLM_PROVIDER", "gemini")
    assert isinstance(get_llm_client(), GeminiClient)

    monkeypatch.setattr(settings, "LLM_PROVIDER", "claude")
    assert isinstance(get_llm_client(), ClaudeClient)

    monkeypatch.setattr(settings, "LLM_PROVIDER", "unknown_provider")
    with pytest.raises(ProviderError) as exc_info:
        get_llm_client()
    assert exc_info.value.status_code == 502


def test_openai_client_prefers_openai_vars_and_falls_back_to_llm_vars(monkeypatch):
    """Verify OPENAI_API_KEY/OPENAI_MODEL override LLM_API_KEY/LLM_MODEL and fall back cleanly."""
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-openai-primary")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-4.1")
    monkeypatch.setattr(settings, "LLM_API_KEY", "generic-key")
    monkeypatch.setattr(settings, "LLM_MODEL", "generic-model")

    c1 = OpenAIClient()
    assert c1.api_key == "sk-openai-primary"
    assert c1.model == "gpt-4.1"

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "")
    c2 = OpenAIClient()
    assert c2.api_key == "generic-key"
    assert c2.model == "generic-model"


@pytest.mark.asyncio
async def test_openai_missing_config_raises_provider_error(monkeypatch):
    """Verify missing API key or model raises clear ProviderError."""
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    monkeypatch.setattr(settings, "LLM_API_KEY", "")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-4.1-mini")

    c = OpenAIClient()
    with pytest.raises(ProviderError) as exc_key:
        await c._call_api("system", [{"role": "user", "content": "hi"}])
    assert exc_key.value.status_code == 502
    assert "API key" in exc_key.value.message

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-valid")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "")
    monkeypatch.setattr(settings, "LLM_MODEL", "")

    c2 = OpenAIClient()
    with pytest.raises(ProviderError) as exc_model:
        await c2._call_api("system", [{"role": "user", "content": "hi"}])
    assert exc_model.value.status_code == 502
    assert "model" in exc_model.value.message.lower()


@pytest.mark.asyncio
async def test_openai_api_key_sent_in_bearer_header_and_json_mode_payload(openai_client):
    """Verify OpenAI endpoint, Authorization Bearer header, system message, and json_object format."""
    envelope = make_openai_envelope(
        {
            "action": "ask_question",
            "question": "What is the model number?",
            "collected_info": {},
            "confidence": 0.1,
        }
    )
    mock_post = AsyncMock(return_value=FakeResponse(text=envelope))
    mock_client = make_mock_async_client(mock_post)

    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        resp = await openai_client.generate_response(
            "System JSON prompt",
            [{"role": "user", "content": "Compressor won't start"}],
        )

    assert resp.action == ActionType.ASK_QUESTION
    assert resp.question == "What is the model number?"

    args, kwargs = mock_post.call_args
    assert args[0] == "https://api.openai.com/v1/chat/completions"
    assert kwargs["headers"]["Authorization"] == f"Bearer {openai_client.api_key}"
    assert openai_client.api_key not in args[0]
    payload = kwargs["json"]
    assert payload["model"] == "gpt-4.1-mini"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["messages"][0] == {"role": "system", "content": "System JSON prompt"}
    assert payload["messages"][1] == {"role": "user", "content": "Compressor won't start"}


@pytest.mark.asyncio
async def test_openai_retry_then_success_and_rate_limit(openai_client):
    """Verify OpenAI client retries on 503 and 429 with exponential backoff."""
    envelope = make_openai_envelope({"action": "ask_question", "question": "Any noise?"})
    mock_post = AsyncMock(
        side_effect=[
            FakeAPIError(429),
            FakeAPIError(503),
            FakeResponse(text=envelope),
        ]
    )
    mock_client = make_mock_async_client(mock_post)

    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        result = await openai_client._call_api(
            "system prompt",
            [{"role": "user", "content": "hi"}],
        )

    assert result == envelope
    assert mock_post.await_count == 3
    assert [call.args[0] for call in mock_sleep.await_args_list] == [1.0, 2.0]


@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [400, 401, 403, 404])
async def test_openai_non_retryable_status_fails_immediately_without_key_leak(
    openai_client, status_code
):
    """Non-retryable OpenAI errors fail immediately and never expose API keys."""
    sensitive_key = "sk-super-secret-openai-99999"
    openai_client.api_key = sensitive_key
    mock_post = AsyncMock(side_effect=FakeAPIError(status_code))
    mock_client = make_mock_async_client(mock_post)

    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(ProviderError) as exc_info:
            await openai_client._call_api(
                "system prompt",
                [{"role": "user", "content": "hi"}],
            )

    assert exc_info.value.status_code == 502
    assert sensitive_key not in exc_info.value.message
    assert mock_post.await_count == 1
    mock_sleep.assert_not_awaited()


@pytest.mark.asyncio
async def test_openai_no_api_key_in_logs_or_network_errors(caplog, openai_client):
    """Ensure OpenAI API keys never appear in warning/error logs or connection failures."""
    sensitive_key = "sk-secret-connect-key-777"
    openai_client.api_key = sensitive_key

    request = httpx.Request("POST", "https://api.openai.com/v1/chat/completions")
    connect_error = httpx.ConnectError("Connection refused", request=request)
    mock_post = AsyncMock(side_effect=connect_error)
    mock_client = make_mock_async_client(mock_post)

    with caplog.at_level(logging.WARNING), \
         patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ProviderError) as exc_info:
            await openai_client._call_api(
                "system prompt",
                [{"role": "user", "content": "hi"}],
            )

    assert sensitive_key not in exc_info.value.message
    for record in caplog.records:
        assert sensitive_key not in record.message


@pytest.mark.asyncio
async def test_openai_invalid_json_retry_mechanism(openai_client):
    """Verify OpenAIClient retries once when initial JSON is invalid and validates on retry."""
    valid_payload = json.dumps(
        {
            "action": "ask_question",
            "question": "What is the error code?",
            "collected_info": {
                "equipment_model": "ZT275",
                "error_code": None,
                "symptoms": [],
                "operating_conditions": None,
                "unknown_fields": [],
            },
            "confidence": 0.2,
            "possible_causes": [],
            "troubleshooting_steps": [],
            "safety_warning": None,
            "escalation_reason": None,
            "sources": [],
        }
    )
    with patch.object(
        openai_client, "_call_api", side_effect=["Not valid JSON", valid_payload]
    ) as mock_api:
        resp = await openai_client.generate_response(
            "System prompt", [{"role": "user", "content": "Hi"}]
        )

    assert resp.action == ActionType.ASK_QUESTION
    assert resp.question == "What is the error code?"
    assert mock_api.call_count == 2


@pytest.mark.asyncio
async def test_openai_end_to_end_start_chat_tamil_and_health(monkeypatch):
    """Verify full FastAPI flow using LLM_PROVIDER=openai including Tamil prompt and /health."""
    monkeypatch.setattr(settings, "LLM_PROVIDER", "openai")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-e2e-test-key")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-4.1-mini")

    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert health_res.json()["configured_provider"] == "openai"
    assert health_res.json()["configured_model"] == "gpt-4.1-mini"

    start_envelope = make_openai_envelope(
        {
            "action": "ask_question",
            "question": "உங்கள் ஏர் கம்ப்ரஸரின் மாதிரி எண் என்ன?",
            "collected_info": {},
            "confidence": 0.1,
        }
    )
    extract_envelope = make_openai_envelope(
        {
            "action": "ask_question",
            "question": "குறியீடு E07 சரிபார்க்கப்படுகிறது.",
            "collected_info": {
                "equipment_model": "Atlas Copco ZT275",
                "error_code": "E07",
                "symptoms": ["abnormal startup vibration"],
            },
            "confidence": 0.3,
        }
    )
    diag_envelope = make_openai_envelope(
        {
            "action": "diagnose",
            "question": None,
            "collected_info": {
                "equipment_model": "Atlas Copco ZT275",
                "error_code": "E07",
                "symptoms": ["abnormal startup vibration"],
                "operating_conditions": "During startup",
            },
            "confidence": 0.5,
            "possible_causes": ["இயந்திர இணைப்பு சீரமைப்பு கோளாறு"],
            "troubleshooting_steps": ["பாதுகாப்பான தூரத்தில் இருந்து கண்காணிக்கவும்"],
            "safety_warning": "பாதுகாப்பு விதிகளைப் பின்பற்றவும்.",
            "sources": [],
        }
    )

    mock_post = AsyncMock(
        side_effect=[
            FakeResponse(text=start_envelope),
            FakeResponse(text=extract_envelope),
            FakeResponse(text=diag_envelope),
        ]
    )
    mock_client = make_mock_async_client(mock_post)

    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.routes.search_client.search_error_code", new_callable=AsyncMock, return_value=[]):
        start_res = client.post(
            "/start",
            json={"equipment_type": "Air Compressor", "language": "Tamil"},
        )
        assert start_res.status_code == 200
        session_id = start_res.json()["session_id"]
        assert "மாதிரி எண்" in start_res.json()["response"]["question"]

        chat_res = client.post(
            "/chat",
            json={
                "session_id": session_id,
                "message": "Model ZT275, error E07, abnormal startup vibration",
            },
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()["response"]
        assert chat_data["action"] == "diagnose"
        assert chat_data["collected_info"]["equipment_model"] == "Atlas Copco ZT275"
        assert chat_data["collected_info"]["error_code"] == "E07"
        assert "sk-e2e-test-key" not in json.dumps(chat_data)
