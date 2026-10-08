from app.providers.base import CompletionRequest, CompletionResult


class MockAdapter:
    key = "mock"

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        return CompletionResult(
            text=(
                f"[mock · {request.capability_name} · {request.model_id}]\n\n"
                f"I would work on this goal:\n{request.prompt}\n\n"
                "Set OPENAI_API_KEY to use a live OpenAI-compatible model."
            )
        )
