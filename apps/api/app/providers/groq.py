"""GroqCloud text completions over its OpenAI-compatible endpoint."""
from app.providers.openai_compatible import OpenAICompatibleAdapter

DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"


class GroqAdapter(OpenAICompatibleAdapter):
    key = "groq"
    _token_limit_field = "max_completion_tokens"
    _missing_key_message = "Groq requires a Groq API key."
    _validation_name = "Groq Validation"
    # GPT-OSS uses the completion budget for both reasoning and the final reply.
    _validation_token_limit = 512

    def __init__(self, *, api_key: str) -> None:
        super().__init__(api_key=api_key, base_url="https://api.groq.com/openai/v1")

    async def validate_connection(self, model_id: str | None = None) -> dict:
        return await super().validate_connection(model_id or DEFAULT_GROQ_MODEL)
