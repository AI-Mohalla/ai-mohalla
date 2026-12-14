import asyncio
import re
from math import isfinite
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from app.config import settings
from app.providers.base import (
    CompletionRequest, CompletionResult, DeliveryState,
    ProviderError, ProviderErrorCode, TokenUsage,
)


def _retry_after(value: str | None, *, now: datetime | None = None) -> float | None:
    if value is None:
        return None
    if re.fullmatch(r"[0-9]+", value.strip()):
        seconds = float(value.strip())
        return seconds if isfinite(seconds) else None
    try:
        timestamp = parsedate_to_datetime(value)
        if timestamp.tzinfo is None:
            return None
        return max(0.0, (timestamp - (now or datetime.now(timezone.utc))).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


def _identifier(value: object) -> str | None:
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", value) else None


def _usage(value: object) -> TokenUsage:
    if not isinstance(value, dict):
        return TokenUsage()
    def count(name: str) -> int | None:
        item = value.get(name)
        return item if type(item) is int and item >= 0 else None
    inputs, outputs, total = count("prompt_tokens"), count("completion_tokens"), count("total_tokens")
    if total is not None and total < (inputs or 0) + (outputs or 0):
        total = None
    return TokenUsage(input_tokens=inputs, output_tokens=outputs, total_tokens=total)


class OpenAICompatibleAdapter:
    key = "openai_compatible"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not self.api_key.strip():
            raise ProviderError(
                "Live mode requires OPENAI_API_KEY.", code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        system_prompt = (
            request.system_prompt
            or "You are AI Mohalla. Accomplish the user's goal clearly. Do not mention model names unless asked."
        )
        conversation = (
            [{"role": "system", "content": system_prompt}, *request.messages]
            if request.messages
            else [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": request.prompt},
            ]
        )
        payload = {
            "model": request.model_id,
            "messages": conversation,
            "temperature": request.temperature if request.temperature is not None else 0.3,
            "max_tokens": request.max_output_tokens,
        }
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    response = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out. Please try again.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            code = (
                ProviderErrorCode.AUTHENTICATION if status in {401, 403}
                else ProviderErrorCode.RATE_LIMIT if status == 429
                else ProviderErrorCode.INVALID_REQUEST if status in {400, 404, 413, 422}
                else ProviderErrorCode.UNAVAILABLE if status >= 500
                else ProviderErrorCode.UNKNOWN
            )
            raise ProviderError(
                f"The model provider returned HTTP {status}.", code=code,
                http_status=status, retry_after_seconds=_retry_after(exc.response.headers.get("retry-after")),
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc
        except ValueError as exc:
            raise ProviderError(
                "The model provider returned an invalid response.", code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                "The model provider returned an invalid response.", code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        if not isinstance(text, str) or not text.strip():
            raise ProviderError(
                "The model provider returned an empty answer.", code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            )
        return CompletionResult(
            text=text, usage=_usage(data.get("usage")),
            provider_request_id=_identifier(response.headers.get("x-request-id")),
            reported_model_id=_identifier(data.get("model")),
            finish_reason=_identifier(choice.get("finish_reason")),
        )
