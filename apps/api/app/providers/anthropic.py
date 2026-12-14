"""Anthropic Messages adapter. No SDK retries or routing policy."""
import httpx
from app.config import settings
from app.providers.base import CompletionRequest, CompletionResult, TokenUsage, ProviderError, ProviderErrorCode, DeliveryState
from app.providers.openai_compatible import _identifier, _retry_after


class AnthropicAdapter:
    key = "anthropic"

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        if not settings.anthropic_api_key.strip():
            raise ProviderError("Anthropic is not configured.", code=ProviderErrorCode.CONFIGURATION, delivery_state=DeliveryState.NOT_DISPATCHED)
        try:
            body: dict = {
                "model": request.model_id,
                "max_tokens": request.max_output_tokens,
                "messages": request.messages or [{"role": "user", "content": request.prompt}],
            }
            if request.system_prompt:
                body["system"] = request.system_prompt
            if request.temperature is not None:
                body["temperature"] = request.temperature
            async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                response = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json=body,
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            code = (ProviderErrorCode.AUTHENTICATION if status in (401, 403) else
                    ProviderErrorCode.RATE_LIMIT if status == 429 else
                    ProviderErrorCode.UNAVAILABLE if status >= 500 else ProviderErrorCode.INVALID_REQUEST)
            raise ProviderError(f"The model provider returned HTTP {status}.", code=code, http_status=status,
                                retry_after_seconds=_retry_after(exc.response.headers.get("retry-after")),
                                delivery_state=DeliveryState.RESPONSE_RECEIVED) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError("The model provider timed out.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.", code=ProviderErrorCode.NETWORK) from exc
        except ValueError as exc:
            raise ProviderError("Invalid provider response.", code=ProviderErrorCode.INVALID_RESPONSE, delivery_state=DeliveryState.RESPONSE_RECEIVED) from exc
        try:
            text = "\n".join(block["text"] for block in data["content"] if block.get("type") == "text")
            if not text.strip():
                raise ValueError()
            usage = data.get("usage")
            if not isinstance(usage, dict):
                usage = {}
            def count(name):
                value = usage.get(name)
                return value if type(value) is int and value >= 0 else None
            inputs, outputs = count("input_tokens"), count("output_tokens")
            return CompletionResult(text=text, usage=TokenUsage(input_tokens=inputs, output_tokens=outputs),
                provider_request_id=_identifier(response.headers.get("request-id")),
                reported_model_id=_identifier(data.get("model")), finish_reason=_identifier(data.get("stop_reason")))
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ProviderError("Invalid provider response.", code=ProviderErrorCode.INVALID_RESPONSE, delivery_state=DeliveryState.RESPONSE_RECEIVED) from exc
