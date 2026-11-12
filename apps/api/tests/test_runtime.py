from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.config import Settings, settings
from app.domain.models import Capability
from app.providers.base import DeliveryState, ProviderError, ProviderErrorCode
from app.providers.factory import get_adapter
from app.providers.mock import MockAdapter
from app.providers.openai_compatible import OpenAICompatibleAdapter


def configured(**overrides) -> Settings:
    values = dict(
        _env_file=None, app_env="production", provider_mode="live",
        database_url="postgresql+psycopg://user:placeholder@db.example/postgres",
        openai_api_key="test-credential", openai_base_url="https://provider.example/v1",
    )
    values.update(overrides)
    return Settings(**values)


def test_valid_production_configuration_is_checked_without_network() -> None:
    configured().validate_runtime()


@pytest.mark.parametrize("overrides, message", [
    ({"provider_mode": "mock"}, "mock execution"),
    ({"database_url": "sqlite+pysqlite:///:memory:"}, "Postgres"),
    ({"openai_api_key": "  "}, "OPENAI_API_KEY"),
    ({"openai_base_url": "http://provider.example/v1"}, "HTTPS"),
    ({"openai_base_url": "https://user:secret@provider.example/v1"}, "without credentials"),
    ({"openai_base_url": "https://provider.example/v1?token=secret"}, "without credentials"),
    ({"openai_base_url": "https://provider.example:bad/v1"}, "valid HTTP"),
])
def test_invalid_production_configuration_is_rejected(overrides: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        configured(**overrides).validate_runtime()


@pytest.mark.parametrize("value", [0, -1, 121, float('inf')])
def test_invalid_timeouts_are_rejected(value: float) -> None:
    with pytest.raises(ValidationError):
        configured(provider_timeout_seconds=value)


def test_mock_mode_does_not_activate_live_calls_when_a_key_exists(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_api_key", "test-credential")
    assert isinstance(get_adapter("openai_compatible"), MockAdapter)


def test_live_mode_never_substitutes_mock_for_missing_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "provider_mode", "live")
    with pytest.raises(ProviderError) as caught:
        get_adapter("openai_compatible")
    assert caught.value.code == ProviderErrorCode.CONFIGURATION
    assert caught.value.delivery_state == DeliveryState.NOT_DISPATCHED


def test_live_mode_uses_live_adapter_and_rejects_mock_capabilities(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "provider_mode", "live")
    monkeypatch.setattr(settings, "openai_api_key", "test-credential")
    assert isinstance(get_adapter("openai_compatible"), OpenAICompatibleAdapter)
    with pytest.raises(ProviderError, match="disabled"):
        get_adapter("mock")


async def test_invalid_production_fails_before_database_work(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import app, lifespan
    from app.persistence import database

    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(database, "SessionLocal", lambda: pytest.fail("No DB work before configuration validation"))
    monkeypatch.setattr(database.Base.metadata, "create_all", lambda **kwargs: pytest.fail("No DDL before validation"))
    with pytest.raises(ValueError, match="mock execution"):
        async with lifespan(app):
            pytest.fail("Invalid production startup cannot succeed")


@pytest.mark.parametrize("catalog", ["empty", "mock", "unknown", "valid"])
async def test_production_catalog_validation_never_creates_tables_or_seeds(monkeypatch: pytest.MonkeyPatch, catalog: str) -> None:
    import app.main as main
    from app.persistence import database

    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "provider_mode", "live")
    monkeypatch.setattr(settings, "openai_api_key", "test-credential")
    monkeypatch.setattr(settings, "openai_base_url", "https://provider.example/v1")
    monkeypatch.setattr(settings, "database_url", "postgresql+psycopg://user:placeholder@db.example/postgres")
    closed = []
    monkeypatch.setattr(database, "SessionLocal", lambda: SimpleNamespace(close=lambda: closed.append(True)))
    monkeypatch.setattr(database.Base.metadata, "create_all", lambda **kwargs: pytest.fail("Production cannot create tables"))
    monkeypatch.setattr(main, "seed_capabilities", lambda db: pytest.fail("Production cannot seed automatically"))
    items = [] if catalog == "empty" else [Capability(
        id="test", name="Test", purpose="Test", supported_tasks=["other"],
        quality_tier=1, cost_tier=1, latency_tier=1,
        provider_key={"mock": "mock", "unknown": "unknown", "valid": "openai_compatible"}[catalog],
        model_id="test-model",
    )]
    monkeypatch.setattr(main, "capabilities_from_rows", lambda db: items)
    if catalog == "valid":
        async with main.lifespan(main.app):
            pass
    else:
        with pytest.raises((RuntimeError, ProviderError)):
            async with main.lifespan(main.app):
                pytest.fail("Invalid catalog cannot start")
    assert closed == [True]


def test_settings_repr_omits_connection_secrets() -> None:
    rendered = repr(configured())
    assert "test-credential" not in rendered
    assert "placeholder" not in rendered
    assert "provider.example" not in rendered
