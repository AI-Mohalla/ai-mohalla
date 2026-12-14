import json
import httpx
import pytest
from sqlalchemy import select

from app.config import settings
from app.persistence import database as persistence
from app.persistence.models import ProviderQuotaRow
from app.providers.base import CompletionRequest, DeliveryState, ProviderError, ProviderErrorCode
from app.providers.limits import reserve
from app.providers.openai_compatible import OpenAICompatibleAdapter


def test_reserve_noop_in_mock_mode(client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "provider_mode", "mock")
    with persistence.SessionLocal() as db:
        reserve(db, "openai_compatible")
        assert db.scalars(select(ProviderQuotaRow)).all() == []


def test_reserve_enforces_rpm_and_rolls_back_on_exhaustion(client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "provider_mode", "live")
    monkeypatch.setattr(settings, "provider_rpm", 2)
    monkeypatch.setattr(settings, "provider_rpd", 10)
    with persistence.SessionLocal() as db:
        reserve(db, "openai_compatible")
        reserve(db, "openai_compatible")
        with pytest.raises(ProviderError) as exc_info:
            reserve(db, "openai_compatible")
        assert exc_info.value.code == ProviderErrorCode.RATE_LIMIT
        assert exc_info.value.delivery_state == DeliveryState.NOT_DISPATCHED
        rows = db.scalars(select(ProviderQuotaRow)).all()
        counts = {row.window.split(":")[0]: row.calls for row in rows}
        assert counts == {"minute": 2, "day": 2}


async def test_openai_compatible_json_mode_sets_response_format(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{\"ok\": true}"}}]})

    client_class = httpx.AsyncClient
    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client_class(transport=transport, **kwargs))

    adapter = OpenAICompatibleAdapter(api_key="test-key", base_url="https://provider.example/v1")
    result = await adapter.complete(
        CompletionRequest(
            prompt="Return JSON",
            model_id="gpt-4o-mini",
            capability_name="JSON Test",
            json_mode=True,
        )
    )
    assert result.text == '{"ok": true}'
    assert captured["payload"]["response_format"] == {"type": "json_object"}
