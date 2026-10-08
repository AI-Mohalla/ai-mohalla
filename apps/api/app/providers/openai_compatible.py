import httpx

from app.config import settings
from app.providers.base import CompletionRequest, CompletionResult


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
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        text = data["choices"][0]["message"]["content"]
        return CompletionResult(text=text)
