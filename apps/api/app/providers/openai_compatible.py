"""OpenAI-compatible /chat/completions adapter with streaming and connectivity validation."""
import asyncio
import json
import re
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import isfinite

import httpx

from app.config import settings
from app.providers.base import (
    CompletionRequest,
    CompletionResult,
    DeliveryState,
    ProviderError,
    ProviderErrorCode,
    TokenUsage,
    classify_http_status_error,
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
    _token_limit_field = "max_tokens"
    _missing_key_message = "Live mode requires OPENAI_API_KEY."
    _validation_name = "OpenAI Validation"
    _validation_token_limit = 16

    def __init__(self, api_key: str | None = None, base_url: str | None = None, *, allow_keyless: bool = False) -> None:
        self.allow_keyless = allow_keyless
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")

    def _build_payload(self, request: CompletionRequest, *, stream: bool = False) -> dict:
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
            self._token_limit_field: request.max_output_tokens,
        }
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        if stream:
            payload["stream"] = True
        return payload

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not self.api_key.strip() and not self.allow_keyless:
            raise ProviderError(
                self._missing_key_message,
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        if not self.api_key:
            headers.pop("Authorization", None)
        payload = self._build_payload(request, stream=False)
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    response = await client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out. Please try again.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPStatusError as exc:
            raise classify_http_status_error(
                exc.response.status_code,
                retry_after=_retry_after(exc.response.headers.get("retry-after")),
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc
        except ValueError as exc:
            raise ProviderError(
                "The model provider returned an invalid response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(
                "The model provider returned an invalid response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        if not isinstance(text, str) or not text.strip():
            raise ProviderError(
                "The model provider returned an empty answer.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            )
        return CompletionResult(
            text=text,
            usage=_usage(data.get("usage")),
            provider_request_id=_identifier(response.headers.get("x-request-id")),
            reported_model_id=_identifier(data.get("model")),
            finish_reason=_identifier(choice.get("finish_reason")),
        )

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        if not self.api_key.strip() and not self.allow_keyless:
            raise ProviderError(
                self._missing_key_message,
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"}
        if not self.api_key:
            headers.pop("Authorization", None)
        payload = self._build_payload(request, stream=True)
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    async with client.stream(
                        "POST", f"{self.base_url}/chat/completions", headers=headers, json=payload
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
                            if raw == "[DONE]":
                                break
                            try:
                                chunk = json.loads(raw)
                                delta = ((chunk.get("choices") or [{}])[0].get("delta") or {}).get("content")
                                if isinstance(delta, str) and delta:
                                    yield delta
                            except ValueError:
                                continue
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out. Please try again.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc

    async def validate_connection(self, model_id: str | None = None) -> dict:
        target = (model_id or settings.mohalla_fast_model or "gpt-4o-mini").strip()
        result = await self.complete(
            CompletionRequest(
                prompt="Reply with OK.",
                model_id=target,
                capability_name=self._validation_name,
                system_prompt="Reply concisely with OK.",
                max_output_tokens=self._validation_token_limit,
                temperature=0.0,
            )
        )
        return {
            "valid": True,
            "model_id": result.reported_model_id or target,
            "sample": result.text.strip()[:80],
        }
