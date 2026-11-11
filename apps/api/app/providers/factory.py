from app.config import settings
from app.providers.base import ProviderAdapter, ProviderError
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def get_adapter(provider_key: str) -> ProviderAdapter:
    if provider_key == "mock":
        return MockAdapter()
    if provider_key == "openai_compatible":
        if not settings.openai_api_key:
            return MockAdapter()
        return OpenAICompatibleAdapter()
    raise ProviderError("The selected capability's provider is not configured.")
