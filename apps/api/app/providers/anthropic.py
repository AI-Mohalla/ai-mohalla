"""Anthropic Messages adapter with streaming, BYOK key support, and validation."""
import asyncio
import json
from collections.abc import AsyncIterator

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
from app.providers.openai_compatible import _identifier, _retry_after


_MODEL_ALIASES: dict[str, str] = {
    "claude-3-5-sonnet-latest": "claude-sonnet-4-20250514",
    "claude-3-5-haiku-latest": "claude-3-5-haiku-20241022",
}


class AnthropicAdapter:
    key = "anthropic"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.anthropic_api_key
        self.base_url = (base_url or "https://api.anthropic.com").rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    def _build_body(self, request: CompletionRequest, *, stream: bool = False) -> dict:
        resolved_model = _MODEL_ALIASES.get(request.model_id, request.model_id)
        body: dict = {
            "model": resolved_model,
            "max_tokens": request.max_output_tokens,
            "messages": request.messages or [{"role": "user", "content": request.prompt}],
        }
        if request.system_prompt:
            body["system"] = request.system_prompt
        if request.temperature is not None:
            body["temperature"] = request.temperature
        if stream:
            body["stream"] = True
        return body

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not self.api_key.strip():
            raise ProviderError(
                "Anthropic is not configured.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        try:
            body = self._build_body(request, stream=False)
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    response = await client.post(
                        f"{self.base_url}/v1/messages",
                        headers=self._headers(),
                        json=body,
                    )
                    response.raise_for_status()
                    data = response.json()
        except httpx.HTTPStatusError as exc:
            raise classify_http_status_error(
                exc.response.status_code,
                retry_after=_retry_after(exc.response.headers.get("retry-after")),
            ) from exc
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc
        except ValueError as exc:
            raise ProviderError(
                "Invalid provider response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc
        try:
            text = "\n".join(block["text"] for block in data["content"] if block.get("type") == "text")
            if not text.strip():
                raise ValueError()
            usage = data.get("usage")
            if not isinstance(usage, dict):
                usage = {}

            def count(name: str) -> int | None:
                value = usage.get(name)
                return value if type(value) is int and value >= 0 else None

            inputs, outputs = count("input_tokens"), count("output_tokens")
            return CompletionResult(
                text=text,
                usage=TokenUsage(input_tokens=inputs, output_tokens=outputs),
                provider_request_id=_identifier(response.headers.get("request-id")),
                reported_model_id=_identifier(data.get("model")),
                finish_reason=_identifier(data.get("stop_reason")),
            )
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ProviderError(
                "Invalid provider response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        if not self.api_key.strip():
            raise ProviderError(
                "Anthropic is not configured.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.NOT_DISPATCHED,
            )
        body = self._build_body(request, stream=True)
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    async with client.stream(
                        "POST", f"{self.base_url}/v1/messages", headers=self._headers(), json=body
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
                                event = json.loads(raw)
                                if event.get("type") == "content_block_delta":
                                    text = (event.get("delta") or {}).get("text")
                                    if isinstance(text, str) and text:
                                        yield text
                            except ValueError:
                                continue
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("The model provider timed out.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc

    async def validate_connection(self, model_id: str | None = None) -> dict:
        target = (model_id or settings.anthropic_model or "claude-3-5-haiku-20241022").strip()
        result = await self.complete(
            CompletionRequest(
                prompt="Reply with OK.",
                model_id=target,
                capability_name="Anthropic Validation",
                system_prompt="Reply concisely with OK.",
                max_output_tokens=16,
                temperature=0.0,
            )
        )
        return {
            "valid": True,
            "model_id": result.reported_model_id or target,
            "sample": result.text.strip()[:80],
        }
