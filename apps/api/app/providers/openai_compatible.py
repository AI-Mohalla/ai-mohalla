import httpx

from app.config import settings
from app.providers.base import CompletionRequest, CompletionResult, ProviderError


class OpenAICompatibleAdapter:
    key = "openai_compatible"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key if api_key is not None else settings.openai_api_key
        self.base_url = (base_url or settings.openai_base_url).rstrip("/")

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": request.model_id,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are AI Mohalla. Accomplish the user's goal clearly. "
                        "Do not mention model names unless asked."
                    ),
                },
                {"role": "user", "content": request.prompt},
            ],
            "temperature": 0.3,
        }
        url = f"{self.base_url}/chat/completions"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.TimeoutException as exc:
            raise ProviderError("The model provider timed out. Please try again.") from exc
        except httpx.HTTPStatusError as exc:
            raise ProviderError(
                f"The model provider returned HTTP {exc.response.status_code}."
            ) from exc
        except httpx.HTTPError as exc:
            raise ProviderError("Could not reach the model provider.") from exc
        except ValueError as exc:
            raise ProviderError("The model provider returned an invalid response.") from exc
        try:
            text = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("The model provider returned an invalid response.") from exc
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("The model provider returned an empty answer.")
        return CompletionResult(text=text)
