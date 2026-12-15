import os
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.persistence.models import UserProviderConfigRow
from app.providers.configuration import definitions
from app.providers.anthropic import AnthropicAdapter
from app.providers.base import DeliveryState, ProviderAdapter, ProviderError, ProviderErrorCode
from app.providers.crypto import decrypt_secret
from app.providers.gemini import GeminiAdapter
from app.providers.groq import GroqAdapter
from app.providers.mock import MockAdapter
from app.providers.ollama import OllamaAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter

_SERVER_KEY_SETTINGS = {
    "openai_compatible": "openai_api_key",
    "anthropic": "anthropic_api_key",
    "gemini": "gemini_api_key",
    "groq": "groq_api_key",
}
SUPPORTED_PROVIDERS: tuple[str, ...] = (*_SERVER_KEY_SETTINGS, "ollama")


def server_api_key(provider_key: str) -> str:
    setting = _SERVER_KEY_SETTINGS.get(provider_key)
    return getattr(settings, setting).strip() if setting else ""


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


def _ollama_adapter() -> ProviderAdapter:
    if not settings.ollama_base_url.strip():
        raise ProviderError(
            "Ollama base URL is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    return OllamaAdapter()


def _groq_adapter() -> ProviderAdapter:
    api_key = server_api_key("groq")
    if not api_key:
        raise ProviderError(
            "Groq is not configured.",
            code=ProviderErrorCode.CONFIGURATION,
            delivery_state=DeliveryState.NOT_DISPATCHED,
        )
    return GroqAdapter(api_key=api_key)


_LIVE_ADAPTERS: dict[str, Callable[[], ProviderAdapter]] = {
    "openai_compatible": _openai_adapter,
    "anthropic": _anthropic_adapter,
    "gemini": _gemini_adapter,
    "groq": _groq_adapter,
    "ollama": _ollama_adapter,
}


def register_provider(provider_key: str, factory_fn: Callable[[], ProviderAdapter]) -> None:
    """Register a live provider adapter factory without modifying routing logic."""
    _LIVE_ADAPTERS[provider_key] = factory_fn


def build_byok_adapter(
    provider_key: str, *, api_key: str = "", base_url: str | None = None
) -> ProviderAdapter:
    cleaned_url = base_url.strip() if base_url and base_url.strip() else None
    if provider_key == "openai_compatible":
        return OpenAICompatibleAdapter(api_key=api_key, base_url=cleaned_url)
    if provider_key == "anthropic":
        return AnthropicAdapter(api_key=api_key, base_url=cleaned_url)
    if provider_key == "gemini":
        return GeminiAdapter(api_key=api_key, base_url=cleaned_url)
    if provider_key == "groq":
        return GroqAdapter(api_key=api_key)
    if provider_key == "ollama":
        return OllamaAdapter(base_url=cleaned_url or settings.ollama_base_url)
    raise ProviderError(
        f"Unsupported provider '{provider_key}'.",
        code=ProviderErrorCode.CONFIGURATION,
        delivery_state=DeliveryState.NOT_DISPATCHED,
    )


def get_adapter(provider_key: str) -> ProviderAdapter:
    custom = definitions()
    if provider_key != "mock" and provider_key not in _LIVE_ADAPTERS and provider_key not in custom:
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
    return _LIVE_ADAPTERS[provider_key]()


def has_active_user_provider(db: Session, user_id: str | None, provider_key: str) -> bool:
    if not user_id:
        return False
    row = db.scalar(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user_id,
            UserProviderConfigRow.provider_key == provider_key,
            UserProviderConfigRow.is_enabled.is_(True),
        )
    )
    if row is None:
        return False
    if provider_key == "ollama":
        return bool(row.base_url and row.base_url.strip())
    return bool(decrypt_secret(row.api_key_encrypted).strip())


def get_adapter_for_user(
    db: Session, user_id: str | None, provider_key: str
) -> tuple[ProviderAdapter, str]:
    """Resolve user-supplied BYOK/local adapter first, falling back to server runtime policy."""
    if user_id:
        row = db.scalar(
            select(UserProviderConfigRow).where(
                UserProviderConfigRow.user_id == user_id,
                UserProviderConfigRow.provider_key == provider_key,
            )
        )
        if row is not None and row.is_enabled:
            if provider_key == "ollama":
                return (
                    OllamaAdapter(base_url=row.base_url or settings.ollama_base_url),
                    "local",
                )
            api_key = decrypt_secret(row.api_key_encrypted)
            if api_key.strip():
                return (
                    build_byok_adapter(
                        provider_key,
                        api_key=api_key,
                        base_url=row.base_url,
                    ),
                    "byok",
                )

    adapter = get_adapter(provider_key)
    source = "mock" if isinstance(adapter, MockAdapter) else "server"
    return adapter, source


def is_configured(provider_key: str) -> bool:
    """Read-only eligibility check; no adapter instantiation or network access."""
    custom = definitions()
    if provider_key in custom:
        return custom[provider_key].enabled if settings.provider_mode == "mock" else custom[provider_key].configured
    if provider_key != "mock" and provider_key not in _LIVE_ADAPTERS:
        return False
    if settings.provider_mode == "mock":
        return True
    return bool(server_api_key(provider_key))


def user_provider_sources(db: Session, user_id: str) -> dict[str, str]:
    """Return map of provider_key -> 'byok' | 'local' | 'server' | 'mock' for a user."""
    rows = db.scalars(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user_id,
            UserProviderConfigRow.is_enabled.is_(True),
        )
    ).all()
    sources: dict[str, str] = {}
    for row in rows:
        if row.provider_key == "ollama" and row.base_url:
            sources["ollama"] = "local"
        elif row.provider_key != "ollama" and decrypt_secret(row.api_key_encrypted).strip():
            sources[row.provider_key] = "byok"

    for key in SUPPORTED_PROVIDERS:
        if key in sources:
            continue
        if settings.provider_mode == "live":
            if server_api_key(key):
                sources[key] = "server"
        elif key != "ollama":
            sources[key] = "mock"
    return sources


def configured_providers_for_user(db: Session, user_id: str) -> set[str] | None:
    """Return eligible providers for Chat Mode routing.

    If the user connected any live BYOK/Ollama providers while global PROVIDER_MODE=mock,
    prefer those connected live providers so Chat Mode executes genuine inference.
    """
    rows = db.scalars(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user_id,
            UserProviderConfigRow.is_enabled.is_(True),
        )
    ).all()
    live_keys: set[str] = set()
    for row in rows:
        if row.provider_key == "ollama" and row.base_url:
            live_keys.add("ollama")
        elif row.provider_key != "ollama" and decrypt_secret(row.api_key_encrypted).strip():
            live_keys.add(row.provider_key)

    if settings.provider_mode == "live":
        live_keys.update(key for key in _SERVER_KEY_SETTINGS if server_api_key(key))
        return live_keys

    return live_keys if live_keys else None
