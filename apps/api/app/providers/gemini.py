"""Google Gemini generateContent adapter with streaming, BYOK support, and validation."""
import asyncio
import json
from collections.abc import AsyncIterator

import httpx

from app.config import DEFAULT_GEMINI_MODEL, settings
from app.providers.base import (
    CompletionRequest,
    CompletionResult,
    DeliveryState,
    ProviderError,
    ProviderErrorCode,
    TokenUsage,
    classify_http_status_error,
)
from app.providers.openai_compatible import _identifier, _retry_after

_GOOGLE_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_REASONING_MODEL = "gemini-3.8-flash"
_LEGACY_MODELS = {
    "gemini-2.5-flash": DEFAULT_GEMINI_MODEL,
    "gemini-2.5-pro": GEMINI_REASONING_MODEL,
}


def _resolve_model_id(model_id: str, base_url: str | None) -> str:
    if not base_url or base_url.rstrip("/") == _GOOGLE_BASE_URL:
        return _LEGACY_MODELS.get(model_id, model_id)
    return model_id


def default_gemini_test_model(base_url: str | None) -> str:
    return _resolve_model_id(settings.gemini_model.strip() or DEFAULT_GEMINI_MODEL, base_url)


class GeminiAdapter:
    key = "gemini"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.base_url = (base_url or _GOOGLE_BASE_URL).rstrip("/")

    def _build_payload(self, request: CompletionRequest, model_id: str) -> dict:
        contents = []
        if request.messages:
            for msg in request.messages:
                role = "model" if msg.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})
        else:
            contents.append({"role": "user", "parts": [{"text": request.prompt}]})

        generation_config: dict = {"maxOutputTokens": request.max_output_tokens}
        if model_id not in _LEGACY_MODELS.values():
            generation_config["temperature"] = request.temperature if request.temperature is not None else 0.3
        payload: dict = {"contents": contents, "generationConfig": generation_config}
        if request.system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}
        return payload

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not self.api_key.strip():
            raise ProviderError(
                "Gemini is not configured.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )

        model_id = _resolve_model_id(request.model_id, self.base_url)
        payload = self._build_payload(request, model_id)
        url = f"{self.base_url}/models/{model_id}:generateContent"
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    response = await client.post(
                        url,
                        headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
                        json=payload,
                    )
                    response.raise_for_status()
                    data = response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError(
                "The model provider timed out.",
                code=ProviderErrorCode.TIMEOUT,
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise classify_http_status_error(
                exc.response.status_code,
                retry_after=_retry_after(exc.response.headers.get("retry-after")),
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                "Could not reach the model provider.",
                code=ProviderErrorCode.NETWORK,
            ) from exc
        except ValueError as exc:
            raise ProviderError(
                "The model provider returned an invalid response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc

        try:
            candidate = data["candidates"][0]
            parts = candidate["content"]["parts"]
            text = "\n".join(part["text"] for part in parts if isinstance(part.get("text"), str))
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                "The model provider returned an invalid response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc

        if not text.strip():
            raise ProviderError(
                "The model provider returned an empty answer.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            )

        usage_raw = data.get("usageMetadata")
        if not isinstance(usage_raw, dict):
            usage = TokenUsage()
        else:
            def count(field: str) -> int | None:
                val = usage_raw.get(field)
                return val if type(val) is int and val >= 0 else None

            inputs = count("promptTokenCount")
            outputs = count("candidatesTokenCount")
            total = count("totalTokenCount")
            if total is not None and total < (inputs or 0) + (outputs or 0):
                total = None
            usage = TokenUsage(input_tokens=inputs, output_tokens=outputs, total_tokens=total)

        return CompletionResult(
            text=text,
            usage=usage,
            provider_request_id=_identifier(response.headers.get("x-goog-request-id")),
            reported_model_id=_identifier(data.get("modelVersion")) or _identifier(model_id),
            finish_reason=_identifier(candidate.get("finishReason")),
        )

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        if not self.api_key.strip():
            raise ProviderError(
                "Gemini is not configured.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        model_id = _resolve_model_id(request.model_id, self.base_url)
        payload = self._build_payload(request, model_id)
        url = f"{self.base_url}/models/{model_id}:streamGenerateContent?alt=sse"
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    async with client.stream(
                        "POST",
                        url,
                        headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key},
                        json=payload,
                    ) as response:
                        if response.status_code >= 400:
                            raise classify_http_status_error(
                                response.status_code,
                                retry_after=_retry_after(response.headers.get("retry-after")),
                            )
                        async for line in response.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            raw = line[6:].strip()
                            try:
                                chunk = json.loads(raw)
                                parts = (((chunk.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [])
                                for p in parts:
                                    t = p.get("text")
                                    if isinstance(t, str) and t:
                                        yield t
                            except ValueError:
                                continue
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc

    async def validate_connection(self, model_id: str | None = None) -> dict:
        target = (model_id or "").strip() or default_gemini_test_model(self.base_url)
        result = await self.complete(
            CompletionRequest(
                prompt="Reply with OK.",
                model_id=target,
                capability_name="Gemini Validation",
                system_prompt="Reply concisely with OK.",
                max_output_tokens=1024,
                temperature=0.0,
            )
        )
        return {
            "valid": True,
            "model_id": result.reported_model_id or target,
            "sample": result.text.strip()[:80],
        }
