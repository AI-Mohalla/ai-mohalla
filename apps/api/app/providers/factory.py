from app.config import settings
from app.providers.base import DeliveryState, ProviderAdapter, ProviderError, ProviderErrorCode
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def get_adapter(provider_key: str) -> ProviderAdapter:
    if provider_key not in {"mock", "openai_compatible"}:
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
    return OpenAICompatibleAdapter()
