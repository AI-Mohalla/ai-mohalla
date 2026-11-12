from app.providers.base import CompletionRequest, CompletionResult, TokenUsage


class MockAdapter:
    key = "mock"

    async def complete(self, request: CompletionRequest) -> CompletionResult:
        return CompletionResult(
            text=(
                f"[mock · {request.capability_name} · {request.model_id}]\n\n"
                f"I would work on this goal:\n{request.prompt}\n\n"
                "Set PROVIDER_MODE=live and configure OPENAI_API_KEY to use a live model."
            ),
            usage=TokenUsage(input_tokens=0, output_tokens=0, total_tokens=0),
            is_mock=True,
        )
