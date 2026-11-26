import asyncio
import json
import logging
import re
from typing import Any, Dict, List

import httpx
from pydantic import ValidationError

from backend.config import settings
from backend.schemas import LLMResponse


# Compatibility placeholder for existing tests that patch
# backend.llm_client.genai.Client.
# This is not used by the production HTTPX implementation.
class _GenAIPlaceholder:
    class Client:
        """Placeholder for the removed GenAI SDK client."""

        pass


genai = _GenAIPlaceholder()

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 4
BACKOFF_DELAYS = [1.0, 2.0, 4.0]

logger = logging.getLogger(__name__)


class ProviderError(Exception):
    """Raised when an LLM provider request fails."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def pydantic_to_gemini_schema(
    pydantic_model: type[LLMResponse],
) -> Dict[str, Any]:
    """Convert a Pydantic model into a Gemini-compatible schema."""

    raw_schema = pydantic_model.model_json_schema()
    defs = raw_schema.get("$defs", {})

    def convert_node(node: Any) -> Any:
        if not isinstance(node, dict):
            return node

        if "$ref" in node:
            ref_name = node["$ref"].split("/")[-1]

            if ref_name in defs:
                return convert_node(defs[ref_name])

            return node

        if "anyOf" in node:
            non_null = [
                item
                for item in node["anyOf"]
                if item.get("type") != "null"
            ]

            if non_null:
                converted = convert_node(non_null[0])
                converted["nullable"] = True
                return converted

        result: Dict[str, Any] = {}

        for key, val in node.items():
            if key in ("title", "$defs", "$schema", "default"):
                continue

            if key == "type":
                result["type"] = val.upper()

            elif key == "properties":
                result["properties"] = {
                    property_name: convert_node(property_schema)
                    for property_name, property_schema in val.items()
                }

            elif key == "items":
                result["items"] = convert_node(val)

            elif key in ("enum", "required", "description"):
                result[key] = val

            else:
                result[key] = (
                    convert_node(val)
                    if isinstance(val, (dict, list))
                    else val
                )

        return result

    return convert_node(raw_schema)


def clean_json_text(text: str) -> str:
    """Remove Markdown code fences from an LLM response."""

    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = re.sub(
            r"^```(?:json)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )

        cleaned = re.sub(
            r"\s*```$",
            "",
            cleaned,
        )

    return cleaned.strip()


class BaseLLMClient:
    async def generate_response(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
    ) -> LLMResponse:
        raise NotImplementedError


class GeminiClient(BaseLLMClient):
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.timeout = settings.REQUEST_TIMEOUT

    def _validate_config(self):
        if not self.api_key:
            raise ProviderError(
                "Gemini API key is not configured. "
                "Please set LLM_API_KEY in your .env file.",
                status_code=502,
            )

        if not self.model:
            raise ProviderError(
                "Gemini model is not configured. "
                "Please set LLM_MODEL in your .env file.",
                status_code=502,
            )

    def _extract_response_text(self, raw_text: str) -> str:
        """
        Extract generated text from Gemini's REST API response envelope.

        If raw_text is a JSON object with Gemini candidates, extract
        candidates[0].content.parts[].text.
        Otherwise, if raw_text is already plain text or direct JSON string,
        return it directly.
        """
        try:
            data = json.loads(raw_text)
        except (ValueError, TypeError):
            return raw_text

        if not isinstance(data, dict):
            return raw_text

        if "error" in data:
            error_data = data.get("error", {})
            message = error_data.get(
                "message",
                "Gemini returned an API error.",
            )
            raise ProviderError(
                f"Gemini API error: {message}",
                status_code=502,
            )

        if "candidates" in data:
            candidates = data.get("candidates")
            if not candidates:
                prompt_feedback = data.get("promptFeedback", {})
                block_reason = prompt_feedback.get("blockReason", "unknown reason")
                raise ProviderError(
                    "Gemini did not return any response candidates. "
                    f"Block reason: {block_reason}.",
                    status_code=502,
                )

            candidate = candidates[0]
            content = candidate.get("content", {})
            parts = content.get("parts", [])
            text_parts = [
                part["text"]
                for part in parts
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            ]

            if not text_parts:
                finish_reason = candidate.get("finishReason", "unknown")
                raise ProviderError(
                    "Gemini returned no text content. "
                    f"Finish reason: {finish_reason}.",
                    status_code=502,
                )

            return "\n".join(text_parts).strip()

        return raw_text

    async def _call_api(
        self,
        system_prompt: str,
        contents: List[Dict[str, Any]],
    ) -> str:
        """Call Gemini via HTTP using httpx with retry logic."""

        self._validate_config()

        url = (
            "https://generativelanguage.googleapis.com/"
            f"v1beta/models/{self.model}:generateContent"
        )

        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        payload = {
            "contents": contents,
            "systemInstruction": {
                "parts": [{"text": system_prompt}],
            },
            "generationConfig": {
                "responseMimeType": "application/json",
            },
        }

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=self.timeout
                ) as client:
                    response = await client.post(
                        url,
                        headers=headers,
                        json=payload,
                    )

                if response.status_code != 200:
                    error = Exception(
                        f"Gemini HTTP error {response.status_code}"
                    )
                    error.code = response.status_code
                    raise error

                if not response.text:
                    raise ProviderError(
                        "Gemini returned an empty response.",
                        status_code=502,
                    )

                return response.text

            except httpx.TimeoutException:
                raise ProviderError(
                    f"Gemini API request timed out after "
                    f"{self.timeout} seconds.",
                    status_code=502,
                )

            except ProviderError:
                raise

            except Exception as exc:
                status = getattr(exc, "code", None)

                if (
                    status in RETRYABLE_STATUS_CODES
                    and attempt < MAX_ATTEMPTS
                ):
                    delay = BACKOFF_DELAYS[
                        min(attempt - 1, len(BACKOFF_DELAYS) - 1)
                    ]

                    logger.warning(
                        "Gemini API attempt %d failed with status %s. "
                        "Retrying in %.1f seconds.",
                        attempt,
                        status,
                        delay,
                    )

                    await asyncio.sleep(delay)
                    continue

                if status in (400, 401, 403, 404):
                    if status == 400:
                        message = (
                            "Gemini rejected the request. "
                            "Please check the request configuration."
                        )
                    elif status in (401, 403):
                        message = (
                            "Gemini API key is invalid "
                            "or not permitted."
                        )
                    else:
                        message = (
                            "Gemini model was not found. "
                            "Please check LLM_MODEL."
                        )

                    raise ProviderError(
                        message,
                        status_code=502,
                    )

                logger.error(
                    "Gemini HTTPX request failed (%s)",
                    type(exc).__name__,
                )

                raise ProviderError(
                    "Unable to communicate with Gemini. "
                    "Please try again.",
                    status_code=502,
                )

        raise ProviderError(
            "Gemini service is temporarily unavailable. "
            "Please try again.",
            status_code=502,
        )

    async def generate_response(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
    ) -> LLMResponse:
        """Generate and validate a structured Gemini response."""

        contents = []

        for message in messages:
            role = (
                "user"
                if message["role"] == "user"
                else "model"
            )

            contents.append(
                {
                    "role": role,
                    "parts": [{"text": message["content"]}],
                }
            )

        raw_text = await self._call_api(
            system_prompt,
            contents,
        )

        extracted_text = self._extract_response_text(raw_text)

        try:
            cleaned = clean_json_text(extracted_text)

            return LLMResponse.model_validate_json(cleaned)

        except (json.JSONDecodeError, ValidationError) as parse_error:
            retry_contents = list(contents)

            retry_contents.append(
                {
                    "role": "model",
                    "parts": [{"text": extracted_text}],
                }
            )

            retry_contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "text": (
                                "Your previous response was invalid. "
                                f"Error: {str(parse_error)}. "
                                "Please output only valid JSON "
                                "matching the required schema."
                            )
                        }
                    ],
                }
            )

            retry_raw = await self._call_api(
                system_prompt,
                retry_contents,
            )

            retry_extracted = self._extract_response_text(retry_raw)

            try:
                retry_cleaned = clean_json_text(retry_extracted)

                return LLMResponse.model_validate_json(
                    retry_cleaned
                )

            except (json.JSONDecodeError, ValidationError) as second_error:
                raise ProviderError(
                    "LLM returned invalid JSON after retry. "
                    f"Error: {str(second_error)}.",
                    status_code=502,
                )


class ClaudeClient(BaseLLMClient):
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.timeout = settings.REQUEST_TIMEOUT

    def _validate_config(self):
        if not self.api_key:
            raise ProviderError(
                "Claude API key is not configured. "
                "Please set LLM_API_KEY in your .env file.",
                status_code=502,
            )

        if not self.model:
            raise ProviderError(
                "Claude model is not configured. "
                "Please set LLM_MODEL in your .env file.",
                status_code=502,
            )

    async def _call_api(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
    ) -> str:
        self._validate_config()

        url = "https://api.anthropic.com/v1/messages"

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [
                {
                    "role": message["role"],
                    "content": message["content"],
                }
                for message in messages
            ],
        }

        try:
            async with httpx.AsyncClient(
                timeout=self.timeout
            ) as client:
                response = await client.post(
                    url,
                    headers=headers,
                    json=payload,
                )

        except httpx.TimeoutException:
            raise ProviderError(
                f"Claude API request timed out after "
                f"{self.timeout} seconds.",
                status_code=502,
            )

        except httpx.RequestError as exc:
            raise ProviderError(
                "Network error while communicating with Claude: "
                f"{type(exc).__name__}",
                status_code=502,
            )

        if response.status_code != 200:
            raise ProviderError(
                f"Claude API error ({response.status_code}).",
                status_code=502,
            )

        try:
            data = response.json()

            return data["content"][0]["text"]

        except (KeyError, IndexError, ValueError):
            raise ProviderError(
                "Unexpected response structure from Claude API.",
                status_code=502,
            )

    async def generate_response(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
    ) -> LLMResponse:
        raw_text = await self._call_api(
            system_prompt,
            messages,
        )

        try:
            cleaned = clean_json_text(raw_text)

            return LLMResponse.model_validate_json(cleaned)

        except (json.JSONDecodeError, ValidationError) as parse_error:
            retry_messages = list(messages)

            retry_messages.append(
                {
                    "role": "assistant",
                    "content": raw_text,
                }
            )

            retry_messages.append(
                {
                    "role": "user",
                    "content": (
                        "Your previous response was invalid. "
                        f"Error: {str(parse_error)}. "
                        "Please output only valid JSON "
                        "matching the required schema."
                    ),
                }
            )

            retry_raw = await self._call_api(
                system_prompt,
                retry_messages,
            )

            try:
                retry_cleaned = clean_json_text(retry_raw)

                return LLMResponse.model_validate_json(
                    retry_cleaned
                )

            except (json.JSONDecodeError, ValidationError) as second_error:
                raise ProviderError(
                    "LLM returned invalid JSON after retry. "
                    f"Error: {str(second_error)}.",
                    status_code=502,
                )


def get_llm_client() -> BaseLLMClient:
    """Return the active LLM client based on environment configuration."""

    provider = settings.LLM_PROVIDER.lower()

    if provider == "gemini":
        return GeminiClient()

    if provider == "claude":
        return ClaudeClient()

    raise ProviderError(
        f"Unsupported LLM provider '{settings.LLM_PROVIDER}'. "
        "Supported options are 'gemini' and 'claude'.",
        status_code=502,
    )
