from typing import Protocol

from pydantic import BaseModel


class CompletionRequest(BaseModel):
    prompt: str
    model_id: str
    capability_name: str


class CompletionResult(BaseModel):
    text: str


class ProviderAdapter(Protocol):
    key: str

    async def complete(self, request: CompletionRequest) -> CompletionResult: ...
