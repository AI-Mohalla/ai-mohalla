from collections.abc import Callable

from app.config import settings
from app.providers.anthropic import AnthropicAdapter
from app.providers.base import DeliveryState, ProviderAdapter, ProviderError, ProviderErrorCode
from app.providers.gemini import GeminiAdapter
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def _openai_adapter() -> ProviderAdapter:
    if not settings.openai_api_key.strip():
        raise ProviderError(
            "OpenAI-compatible provider is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    return OpenAICompatibleAdapter()


def _anthropic_adapter() -> ProviderAdapter:
    if not settings.anthropic_api_key.strip():
        raise ProviderError(
            "Anthropic is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    return AnthropicAdapter()


def _gemini_adapter() -> ProviderAdapter:
    if not settings.gemini_api_key.strip():
        raise ProviderError(
            "Gemini is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    return GeminiAdapter()


_LIVE_ADAPTERS: dict[str, Callable[[], ProviderAdapter]] = {
    "openai_compatible": _openai_adapter,
    "anthropic": _anthropic_adapter,
    "gemini": _gemini_adapter,
}


def register_provider(provider_key: str, factory_fn: Callable[[], ProviderAdapter]) -> None:
    """Register a live provider adapter factory without modifying routing logic."""
    _LIVE_ADAPTERS[provider_key] = factory_fn


def get_adapter(provider_key: str) -> ProviderAdapter:
    if provider_key != "mock" and provider_key not in _LIVE_ADAPTERS:
        raise ProviderError(
            "The selected capability's provider is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    try:
        settings.validate_runtime()
    except ValueError as exc:
        raise ProviderError(
            str(exc),
            code=ProviderErrorCode.CONFIGURATION,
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
    return _LIVE_ADAPTERS[provider_key]()


def is_configured(provider_key: str) -> bool:
    """Read-only eligibility check; no adapter instantiation or network access."""
    if provider_key != "mock" and provider_key not in _LIVE_ADAPTERS:
        return False
    if settings.provider_mode == "mock":
        return True
    if provider_key == "openai_compatible":
        return bool(settings.openai_api_key.strip())
    if provider_key == "anthropic":
        return bool(settings.anthropic_api_key.strip())
    if provider_key == "gemini":
        return bool(settings.gemini_api_key.strip())
    return False
