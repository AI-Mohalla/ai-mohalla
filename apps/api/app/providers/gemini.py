"""Google Gemini generateContent adapter. No SDK retries or routing policy."""
import asyncio

import httpx

from app.config import settings
from app.providers.base import (
    CompletionRequest,
    CompletionResult,
    DeliveryState,
    ProviderError,
    ProviderErrorCode,
    TokenUsage,
)
from app.providers.openai_compatible import _identifier, _retry_after


class GeminiAdapter:
    key = "gemini"

    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.gemini_api_key

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not self.api_key.strip():
            raise ProviderError(
                "Gemini is not configured.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )

        contents = []
        if request.messages:
            for msg in request.messages:
                role = "model" if msg.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": msg.get("content", "")}]})
        else:
            contents.append({"role": "user", "parts": [{"text": request.prompt}]})

        payload: dict = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": request.max_output_tokens,
                "temperature": request.temperature if request.temperature is not None else 0.3,
            },
        }
        if request.system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": request.system_prompt}]}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{request.model_id}:generateContent"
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
            status = exc.response.status_code
            code = (
                ProviderErrorCode.AUTHENTICATION
                if status in (401, 403)
                else ProviderErrorCode.RATE_LIMIT
                if status == 429
                else ProviderErrorCode.UNAVAILABLE
                if status >= 500
                else ProviderErrorCode.INVALID_REQUEST
            )
            raise ProviderError(
                f"The model provider returned HTTP {status}.",
                code=code,
                http_status=status,
                retry_after_seconds=_retry_after(exc.response.headers.get("retry-after")),
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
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
            reported_model_id=_identifier(data.get("modelVersion")) or _identifier(request.model_id),
            finish_reason=_identifier(candidate.get("finishReason")),
        )
