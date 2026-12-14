"""Local Ollama /api/chat and /api/tags adapter with streaming and model discovery."""
import asyncio
import json
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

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
from app.providers.openai_compatible import _identifier


def validate_ollama_base_url(base_url: str) -> str:
    cleaned = base_url.strip().rstrip("/")
    parsed = urlsplit(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Ollama URL must be a valid HTTP(S) URL such as http://127.0.0.1:11434.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Ollama URL must not include credentials or query strings.")
    if parsed.hostname.lower().startswith("169.254."):
        raise ValueError("Metadata addresses are not permitted.")
    return cleaned


class OllamaAdapter:
    key = "ollama"

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = validate_ollama_base_url(base_url or settings.ollama_base_url)

    def _build_payload(self, request: CompletionRequest, *, stream: bool = False) -> dict:
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        if request.messages:
            messages.extend(request.messages)
        else:
            messages.append({"role": "user", "content": request.prompt})
        return {
            "model": request.model_id,
            "messages": messages,
            "stream": stream,
            "options": {
                "temperature": request.temperature if request.temperature is not None else 0.3,
                "num_predict": request.max_output_tokens,
            },
        }

    async def list_local_models(self) -> list[dict]:
        try:
            async with asyncio.timeout(min(settings.provider_timeout_seconds, 10.0)):
                async with httpx.AsyncClient(timeout=10.0) as client:
                    response = await client.get(f"{self.base_url}/api/tags")
                    response.raise_for_status()
                    data = response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("Local Ollama server timed out.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPStatusError as exc:
            raise classify_http_status_error(exc.response.status_code) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Could not connect to Ollama at {self.base_url}. Ensure `ollama serve` is running.",
                code=ProviderErrorCode.NETWORK,
            ) from exc
        except ValueError as exc:
            raise ProviderError(
                "Invalid response from Ollama /api/tags.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc

        raw_models = data.get("models")
        if not isinstance(raw_models, list):
            return []
        discovered = []
        for item in raw_models:
            if not isinstance(item, dict) or not isinstance(item.get("name"), str):
                continue
            details = item.get("details") if isinstance(item.get("details"), dict) else {}
            discovered.append(
                {
                    "name": item["name"],
                    "parameter_size": details.get("parameter_size") or "",
                    "family": details.get("family") or "",
                    "size_bytes": item.get("size"),
                }
            )
        return discovered

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        payload = self._build_payload(request, stream=False)
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    response = await client.post(f"{self.base_url}/api/chat", json=payload)
                    response.raise_for_status()
                    data = response.json()
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("Ollama timed out while generating.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPStatusError as exc:
            raise classify_http_status_error(exc.response.status_code) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Could not reach Ollama at {self.base_url}. Ensure Ollama is running.",
                code=ProviderErrorCode.NETWORK,
            ) from exc
        except ValueError as exc:
            raise ProviderError(
                "Ollama returned invalid JSON.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            ) from exc

        message = data.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise ProviderError(
                "Ollama returned an empty response.",
                code=ProviderErrorCode.INVALID_RESPONSE,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            )

        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")
        inputs = in_tok if type(in_tok) is int and in_tok >= 0 else None
        outputs = out_tok if type(out_tok) is int and out_tok >= 0 else None
        total = (inputs + outputs) if inputs is not None and outputs is not None else None
        return CompletionResult(
            text=text,
            usage=TokenUsage(input_tokens=inputs, output_tokens=outputs, total_tokens=total),
            reported_model_id=_identifier(data.get("model")) or _identifier(request.model_id),
            finish_reason=_identifier(data.get("done_reason") or ("stop" if data.get("done") else None)),
        )

    async def stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        payload = self._build_payload(request, stream=True)
        try:
            async with asyncio.timeout(settings.provider_timeout_seconds):
                async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
                    async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
                        if response.status_code >= 400:
                            raise classify_http_status_error(response.status_code)
                        async for line in response.aiter_lines():
                            if not line.strip():
                                continue
                            try:
                                chunk = json.loads(line)
                                content = (chunk.get("message") or {}).get("content")
                                if isinstance(content, str) and content:
                                    yield content
                            except ValueError:
                                continue
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise ProviderError("Ollama timed out while streaming.", code=ProviderErrorCode.TIMEOUT) from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Could not reach Ollama at {self.base_url}.",
                code=ProviderErrorCode.NETWORK,
            ) from exc

    async def validate_connection(self, model_id: str | None = None) -> dict:
        local_models = await self.list_local_models()
        target = (model_id or "").strip() or (local_models[0]["name"] if local_models else "")
        if not target:
            raise ProviderError(
                "Ollama is reachable, but no local models are installed. Pull one with `ollama pull llama3.2`.",
                code=ProviderErrorCode.CONFIGURATION,
                delivery_state=DeliveryState.RESPONSE_RECEIVED,
            )
        result = await self.complete(
            CompletionRequest(
                prompt="Reply with OK.",
                model_id=target,
                capability_name="Ollama Validation",
                system_prompt="Reply concisely with OK.",
                max_output_tokens=16,
                temperature=0.0,
            )
        )
        return {
            "valid": True,
            "model_id": result.reported_model_id or target,
            "discovered_models": [m["name"] for m in local_models],
            "sample": result.text.strip()[:80],
        }
