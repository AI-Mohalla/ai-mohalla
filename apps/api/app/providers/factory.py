from app.config import settings
from app.providers.base import DeliveryState, ProviderAdapter, ProviderError, ProviderErrorCode
from app.providers.anthropic import AnthropicAdapter
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def get_adapter(provider_key: str) -> ProviderAdapter:
    if provider_key not in {"mock", "openai_compatible", "anthropic"}:
        raise ProviderError(
            "The selected capability's provider is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    try:
        settings.validate_runtime()
    except ValueError as exc:
        raise ProviderError(
            str(exc), code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        ) from exc
    if settings.provider_mode == "mock":
        return MockAdapter()
    if provider_key == "mock":
        raise ProviderError(
            "Mock capabilities are disabled in live mode.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    if provider_key == "anthropic":
        if not settings.anthropic_api_key.strip():
            raise ProviderError("Anthropic is not configured.", code=ProviderErrorCode.CONFIGURATION, delivery_state=DeliveryState.NOT_DISPATCHED)
        return AnthropicAdapter()
    if not settings.openai_api_key.strip():
        raise ProviderError("OpenAI-compatible provider is not configured.", code=ProviderErrorCode.CONFIGURATION, delivery_state=DeliveryState.NOT_DISPATCHED)
    return OpenAICompatibleAdapter()


def is_configured(provider_key: str) -> bool:
    """Read-only eligibility check; no adapter instantiation or network access."""
    if provider_key not in {"mock", "openai_compatible", "anthropic"}:
        return False
    if settings.provider_mode == "mock":
        return True
    return bool(settings.anthropic_api_key.strip()) if provider_key == "anthropic" else bool(settings.openai_api_key.strip()) if provider_key == "openai_compatible" else False
