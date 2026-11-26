# Updated Gemini retry tests to work with httpx implementation
import logging
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from backend.llm_client import GeminiClient, ProviderError

# Helper classes for mocked responses
class FakeAPIError(Exception):
    def __init__(self, code):
        super().__init__(f"Fake Gemini error: {code}")
        self.code = code

class FakeResponse:
    def __init__(self, text='{"action": "ask_question"}'):
        self.text = text
        self.status_code = 200

# Fixture for a Gemini client with deterministic config
@pytest.fixture
def gemini_client():
    client = GeminiClient()
    client.api_key = "test_api_key_12345"
    client.model = "gemini-3.8-flash"
    return client

# Utility to build a mock AsyncClient that returns the provided mock_post callable
def make_mock_async_client(mock_post):
    mock_client = AsyncMock()
    mock_client.__aenter__.return_value = mock_client
    mock_client.__aexit__.return_value = False
    mock_client.post = mock_post
    return mock_client

@pytest.mark.asyncio
async def test_gemini_retry_then_success(gemini_client):
    """Retry after 503 and succeed on the second attempt."""
    mock_post = AsyncMock(side_effect=[FakeAPIError(503), FakeResponse()])
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        result = await gemini_client._call_api(
            "system prompt",
            [{"role": "user", "parts": [{"text": "hi"}]}],
        )
        assert result == '{"action": "ask_question"}'
        assert mock_post.await_count == 2
        mock_sleep.assert_awaited_once_with(1.0)

@pytest.mark.asyncio
async def test_gemini_all_attempts_fail_503(gemini_client):
    """Fail after four unsuccessful attempts."""
    mock_post = AsyncMock(side_effect=[FakeAPIError(503)] * 4)
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(ProviderError) as exc_info:
            await gemini_client._call_api(
                "system prompt",
                [{"role": "user", "parts": [{"text": "hi"}]}],
            )
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == (
            "Unable to communicate with Gemini. Please try again."
        )
        assert mock_post.await_count == 4
        assert mock_sleep.await_count == 3
        assert [call.args[0] for call in mock_sleep.await_args_list] == [1.0, 2.0, 4.0]

@pytest.mark.asyncio
@pytest.mark.parametrize("status_code", [400, 401, 403, 404])
async def test_gemini_immediate_failure_non_retryable(gemini_client, status_code):
    """Non‑retryable errors must fail immediately."""
    mock_post = AsyncMock(side_effect=FakeAPIError(status_code))
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        with pytest.raises(ProviderError) as exc_info:
            await gemini_client._call_api(
                "system prompt",
                [{"role": "user", "parts": [{"text": "hi"}]}],
            )
        expected_messages = {
            400: ("Gemini rejected the request. Please check the request configuration."),
            401: "Gemini API key is invalid or not permitted.",
            403: "Gemini API key is invalid or not permitted.",
            404: ("Gemini model was not found. Please check LLM_MODEL."),
        }
        assert exc_info.value.status_code == 502
        assert exc_info.value.message == expected_messages[status_code]
        assert mock_post.await_count == 1
        mock_sleep.assert_not_awaited()

@pytest.mark.asyncio
async def test_gemini_retry_with_rate_limit(gemini_client):
    """Retry after rate‑limit errors using increasing delays."""
    mock_post = AsyncMock(side_effect=[
        FakeAPIError(429),
        FakeAPIError(429),
        FakeAPIError(429),
        FakeResponse(),
    ])
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
        result = await gemini_client._call_api(
            "system prompt",
            [{"role": "user", "parts": [{"text": "hi"}]}],
        )
        assert result == '{"action": "ask_question"}'
        assert mock_post.await_count == 4
        assert [call.args[0] for call in mock_sleep.await_args_list] == [1.0, 2.0, 4.0]

@pytest.mark.asyncio
async def test_gemini_no_api_key_in_retry_error_message(caplog, gemini_client):
    """Ensure API keys never appear in errors or retry logs."""
    sensitive_key = "super_secret_gemini_key_98765"
    gemini_client.api_key = sensitive_key
    mock_post = AsyncMock(side_effect=[FakeAPIError(503)] * 4)
    mock_client = make_mock_async_client(mock_post)
    with caplog.at_level(logging.WARNING), \
         patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client), \
         patch("backend.llm_client.asyncio.sleep", new_callable=AsyncMock):
        with pytest.raises(ProviderError) as exc_info:
            await gemini_client._call_api(
                "system prompt",
                [{"role": "user", "parts": [{"text": "hi"}]}],
            )
        assert sensitive_key not in exc_info.value.message
        for record in caplog.records:
            assert sensitive_key not in record.message

@pytest.mark.asyncio
async def test_gemini_no_leak_in_connect_error(gemini_client):
    """Ensure network errors do not expose the API key."""
    sensitive_key = "secret_key_abcdef"
    gemini_client.api_key = sensitive_key
    request = httpx.Request("POST", "https://generativelanguage.googleapis.com/test")
    connect_error = httpx.ConnectError("Connection refused", request=request)
    mock_post = AsyncMock(side_effect=connect_error)
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ProviderError) as exc_info:
            await gemini_client._call_api(
                "system prompt",
                [{"role": "user", "parts": [{"text": "hi"}]}],
            )
        assert sensitive_key not in exc_info.value.message
        assert exc_info.value.message == "Unable to communicate with Gemini. Please try again."

@pytest.mark.asyncio
async def test_gemini_api_key_passed_in_header(gemini_client):
    """Verify the API key is sent via the x-goog-api-key header, not in URL."""
    mock_post = AsyncMock(return_value=FakeResponse())
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        await gemini_client._call_api(
            "system prompt",
            [{"role": "user", "parts": [{"text": "hi"}]}],
        )
        args, kwargs = mock_post.call_args
        assert "x-goog-api-key" in kwargs.get("headers", {})
        assert kwargs["headers"]["x-goog-api-key"] == gemini_client.api_key
        assert "key=" not in args[0]

@pytest.mark.asyncio
async def test_gemini_non_retryable_error_body_with_api_key_does_not_leak(gemini_client):
    """Ensure API key is not exposed in an error message."""
    sensitive_key = gemini_client.api_key
    mock_post = AsyncMock(side_effect=FakeAPIError(400))
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        with pytest.raises(ProviderError) as exc_info:
            await gemini_client._call_api(
                "system prompt",
                [{"role": "user", "parts": [{"text": "hi"}]}],
            )
        assert sensitive_key not in exc_info.value.message


@pytest.mark.asyncio
async def test_gemini_extract_response_text_from_envelope(gemini_client):
    """Verify generated JSON text is extracted from Gemini response envelope."""
    import json
    envelope = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": '{"action": "ask_question", "question": "What is the model?"}'}
                    ],
                    "role": "model",
                },
                "finishReason": "STOP",
            }
        ]
    }
    extracted = gemini_client._extract_response_text(json.dumps(envelope))
    assert extracted == '{"action": "ask_question", "question": "What is the model?"}'


@pytest.mark.asyncio
async def test_gemini_generate_response_parses_envelope(gemini_client):
    """Verify generate_response properly extracts candidate parts text and parses LLMResponse."""
    import json
    envelope = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {
                            "text": (
                                '{"action": "ask_question", "question": "Check pressure gauge?", '
                                '"confidence": 0.8, "possible_causes": [], "troubleshooting_steps": []}'
                            )
                        }
                    ]
                }
            }
        ]
    }
    mock_post = AsyncMock(return_value=FakeResponse(text=json.dumps(envelope)))
    mock_client = make_mock_async_client(mock_post)
    with patch("backend.llm_client.httpx.AsyncClient", return_value=mock_client):
        resp = await gemini_client.generate_response(
            "system prompt",
            [{"role": "user", "content": "hi"}],
        )
        assert resp.action.value == "ask_question"
        assert resp.question == "Check pressure gauge?"
