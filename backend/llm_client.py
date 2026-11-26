import asyncio
import json
import logging
import re
from typing import Any, Dict, List

import httpx
from pydantic import ValidationError

from backend.config import settings
from backend.schemas import LLMResponse
# Dummy placeholder for the removed genai import, to keep tests that patch backend.llm_client.genai.Client working.
class _GenAIPlaceholder:
    class Client:
        """Placeholder for the original genai.Client. Not used in production."""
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
            non_null = [item for item in node["anyOf"] if item.get("type") != "null"]
            if non_null:
                converted = convert_node(non_null[0])
                converted["nullable"] = True
                return converted
        result: Dict[str, Any] = {}
        for key, val in node.items():
            if key in ("title", "$defs", "default"):
                continue
            if key == "type":
                result["type"] = val.upper()
            elif key == "properties":
                result["properties"] = {pk: convert_node(pv) for pk, pv in val.items()}
            elif key == "items":
                result["items"] = convert_node(val)
            elif key in ("enum", "required", "description"):
                result[key] = val
            else:
                result[key] = convert_node(val) if isinstance(val, (dict, list)) else val
        return result
    return convert_node(raw_schema)

def clean_json_text(text: str) -> str:
    """Remove Markdown code fences from an LLM response."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\\s*", "", cleaned)
        cleaned = re.sub(r"\\s*```$", "", cleaned)
    return cleaned.strip()

class BaseLLMClient:
    async def generate_response(self, system_prompt: str, messages: List[Dict[str, str]]) -> LLMResponse:
        raise NotImplementedError

class GeminiClient(BaseLLMClient):
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.timeout = settings.REQUEST_TIMEOUT

    def _validate_config(self):
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured. Please set LLM_API_KEY in your .env file.", status_code=502)
        if not self.model:
            raise ProviderError("Gemini model is not configured. Please set LLM_MODEL in your .env file.", status_code=502)

    async def _call_api(self, system_prompt: str, contents: List[Dict[str, Any]]) -> str:
        """Call Gemini via HTTP using httpx with retry logic."""
        self._validate_config()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
                    headers = {"x-goog-api-key": self.api_key}
                    payload = {
                        "contents": contents,
                        "systemInstruction": {
                            "role": "system",
                            "parts": [{"text": system_prompt}],
                        },
                    }
                    resp = await client.post(url, headers=headers, json=payload)
                if resp.status_code != 200:
                    err = Exception(f"Gemini HTTP error {resp.status_code}")
                    err.code = resp.status_code
                    raise err
                if not resp.text:
                    raise ProviderError("Gemini returned an empty response.", status_code=502)
                return resp.text
            except asyncio.TimeoutError:
                raise ProviderError(f"Gemini API request timed out after {self.timeout} seconds.", status_code=502)
            except ProviderError:
                raise
            except Exception as exc:
                status = getattr(exc, "code", None)
                if status in RETRYABLE_STATUS_CODES and attempt < MAX_ATTEMPTS:
                    delay = BACKOFF_DELAYS[attempt - 1] if attempt - 1 < len(BACKOFF_DELAYS) else BACKOFF_DELAYS[-1]
                    logger.warning("Gemini API attempt %d failed with status %s; retrying in %.1fs", attempt, status, delay)
                    await asyncio.sleep(delay)
                    continue
                if status in (400, 401, 403, 404):
                    if status == 400:
                        message = "Gemini rejected the request. Please check the request configuration."
                    elif status in (401, 403):
                        message = "Gemini API key is invalid or not permitted."
                    else:
                        message = "Gemini model was not found. Please check LLM_MODEL."
                    raise ProviderError(message, status_code=502)
                logger.error("Gemini SDK request failed (%s)", type(exc).__name__)
                raise ProviderError("Unable to communicate with Gemini. Please try again.", status_code=502)
        raise ProviderError("Gemini service is temporarily unavailable. Please try again.", status_code=502)

    async def generate_response(self, system_prompt: str, messages: List[Dict[str, str]]) -> LLMResponse:
        contents = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        raw_text = await self._call_api(system_prompt, contents)
        try:
            cleaned = clean_json_text(raw_text)
            return LLMResponse.model_validate_json(cleaned)
        except (json.JSONDecodeError, ValidationError) as parse_err:
            retry_contents = list(contents)
            retry_contents.append({"role": "model", "parts": [{"text": raw_text}]})
            retry_contents.append({"role": "user", "parts": [{"text": f"Your previous response was invalid. Error: {str(parse_err)}. Please output only valid JSON matching the schema."}]})
            retry_raw = await self._call_api(system_prompt, retry_contents)
            try:
                retry_cleaned = clean_json_text(retry_raw)
                return LLMResponse.model_validate_json(retry_cleaned)
            except (json.JSONDecodeError, ValidationError) as second_err:
                raise ProviderError(f"LLM returned invalid JSON after retry. Error: {str(second_err)}.", status_code=502)

class ClaudeClient(BaseLLMClient):
    def __init__(self):
        self.api_key = settings.LLM_API_KEY
        self.model = settings.LLM_MODEL
        self.timeout = settings.REQUEST_TIMEOUT

    def _validate_config(self):
        if not self.api_key:
            raise ProviderError("Claude API key is not configured. Please set LLM_API_KEY in your .env file.", status_code=502)
        if not self.model:
            raise ProviderError("Claude model is not configured. Please set LLM_MODEL in your .env file.", status_code=502)

    async def _call_api(self, system_prompt: str, messages: List[Dict[str, str]]) -> str:
        self._validate_config()
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        payload = {
            "model": self.model,
            "max_tokens": 2048,
            "system": system_prompt,
            "messages": [{"role": m["role"], "content": m["content"]} for m in messages],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                res = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException:
            raise ProviderError(f"Claude API request timed out after {self.timeout} seconds.", status_code=502)
        except httpx.RequestError as exc:
            raise ProviderError(f"Network error while communicating with Claude API: {type(exc).__name__}", status_code=502)
        if res.status_code != 200:
            raise ProviderError(f"Claude API error ({res.status_code}).", status_code=502)
        try:
            data = res.json()
            return data["content"][0]["text"]
        except (KeyError, IndexError, ValueError):
            raise ProviderError("Unexpected response structure from Claude API.", status_code=502)

    async def generate_response(self, system_prompt: str, messages: List[Dict[str, str]]) -> LLMResponse:
        raw_text = await self._call_api(system_prompt, messages)
        try:
            cleaned = clean_json_text(raw_text)
            return LLMResponse.model_validate_json(cleaned)
        except (json.JSONDecodeError, ValidationError) as parse_err:
            retry_messages = list(messages)
            retry_messages.append({"role": "assistant", "content": raw_text})
            retry_messages.append({"role": "user", "content": f"Your previous response was invalid. Error: {str(parse_err)}. Please output only valid JSON matching the schema."})
            retry_raw = await self._call_api(system_prompt, retry_messages)
            try:
                retry_cleaned = clean_json_text(retry_raw)
                return LLMResponse.model_validate_json(retry_cleaned)
            except (json.JSONDecodeError, ValidationError) as second_err:
                raise ProviderError(f"LLM returned invalid JSON after retry. Error: {str(second_err)}.", status_code=502)

def get_llm_client() -> BaseLLMClient:
    """Return the active LLM client based on environment configuration."""
    provider = settings.LLM_PROVIDER.lower()
    if provider == "gemini":
        return GeminiClient()
    elif provider == "claude":
        return ClaudeClient()
    else:
        raise ProviderError(f"Unsupported LLM provider '{settings.LLM_PROVIDER}'. Supported options are 'gemini' and 'claude'.", status_code=502)
