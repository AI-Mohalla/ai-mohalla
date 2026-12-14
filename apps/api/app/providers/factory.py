import os
from app.config import settings
from app.providers.configuration import definitions
from app.providers.base import DeliveryState, ProviderAdapter, ProviderError, ProviderErrorCode
from app.providers.anthropic import AnthropicAdapter
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def get_adapter(provider_key: str) -> ProviderAdapter:
    custom = definitions()
    if provider_key not in {"mock", "openai_compatible", "anthropic"} and provider_key not in custom:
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
    if provider_key in custom:
        definition = custom[provider_key]
        if not definition.configured:
            raise ProviderError("Provider is disabled or missing credentials.", code=ProviderErrorCode.CONFIGURATION, delivery_state=DeliveryState.NOT_DISPATCHED)
        adapter = OpenAICompatibleAdapter(api_key=os.environ.get(definition.api_key_env, "") if definition.api_key_env else "", base_url=definition.base_url, allow_keyless=definition.api_key_env is None)
        adapter.key = provider_key
        return adapter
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
    custom = definitions()
    if provider_key in custom:
        return custom[provider_key].enabled if settings.provider_mode == "mock" else custom[provider_key].configured
    if provider_key not in {"mock", "openai_compatible", "anthropic"}:
        return False
    if settings.provider_mode == "mock":
        return True
    return bool(settings.anthropic_api_key.strip()) if provider_key == "anthropic" else bool(settings.openai_api_key.strip()) if provider_key == "openai_compatible" else False
