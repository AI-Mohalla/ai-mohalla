"""Routing evidence survives catalog edits and provider failures."""
import pytest
from sqlalchemy import update

from app.domain.models import Preference, TaskUnderstanding
from app.domain.registry import RegistrySnapshot
from app.domain.routing import RoutingDecision
from app.orchestration.select import route_capabilities
from app.persistence import database as persistence
from app.persistence.models import CapabilityRow
from app.providers.base import DeliveryState, ProviderError, ProviderErrorCode
from app.providers.mock import MockAdapter


@pytest.mark.parametrize("provider_fails", [False, True])
def test_saved_decision_reproduces_after_catalog_change(client, monkeypatch, provider_fails):
    if provider_fails:
        class FailingAdapter:
            key = "mock"

            async def complete(self, request):
                raise ProviderError("Remote outcome unknown.")

        monkeypatch.setattr("app.orchestration.pipeline.get_adapter", lambda key: FailingAdapter())
    response = client.post("/v1/runs", json={"goal": "Explain gravity", "preference": "quality"})
    assert response.status_code == 200
    submitted = response.json()
    config = submitted["execution"]["configuration"]
    assert config["routing_record_version"] == "routing-record-v1"
    assert submitted["execution"]["status"] == ("outcome_unknown" if provider_fails else "succeeded")
    with persistence.SessionLocal() as db:
        db.execute(update(CapabilityRow).values(quality_tier=1, available=False))
        db.commit()
    saved = client.get("/v1/runs/" + submitted["run_id"]).json()["execution"]["configuration"]
    assert saved == config
    catalog = RegistrySnapshot.model_validate(saved["catalog_snapshot"])
    decision = RoutingDecision.model_validate(saved["routing_decision"])
    reproduced = route_capabilities(
        list(catalog.capabilities), Preference.QUALITY,
        TaskUnderstanding.model_validate(saved["task_understanding"]),
        registry_revision=catalog.revision,
    )
    assert reproduced == decision
    assert decision.selected_capability_id == "general-strong"
    assert decision.registry_revision == saved["registry_revision"]
    assert len(decision.candidates) == 2
    assert all(c.breakdown is not None for c in decision.candidates)


def test_catalog_routing_records_fallback_after_definitive_rejection(client, monkeypatch):
    class RateLimitedAdapter:
        key = "mock"

        async def complete(self, request):
            raise ProviderError("Rate limited.", code=ProviderErrorCode.RATE_LIMIT,
                                delivery_state=DeliveryState.RESPONSE_RECEIVED)

    with persistence.SessionLocal() as db:
        db.execute(update(CapabilityRow).where(CapabilityRow.id == "general-fast")
                   .values(provider_key="anthropic"))
        db.commit()
    monkeypatch.setattr("app.orchestration.pipeline.get_adapter", lambda key: RateLimitedAdapter())
    monkeypatch.setattr("app.orchestration.execution.get_adapter", lambda key: MockAdapter())
    settings = client.put("/v1/routing/settings", json={"max_attempts": 2})
    assert settings.status_code == 200
    request = {"goal": "Explain gravity", "preference": "quality"}
    preview = client.post("/v1/routing/preview", json=request).json()
    response = client.post("/v1/runs", json=request)
    assert response.status_code == 200
    run = response.json()
    assert run["status"] == "succeeded"
    assert run["trace"]["fallback_used"]
    assert run["trace"]["capability_id"] == "general-fast"
    execution = run["execution"]
    assert execution["configuration"]["routing_record_version"] == "routing-record-v2"
    assert execution["configuration"]["routing_decision"] == preview
    assert [attempt["status"] for attempt in execution["attempts"]] == ["failed", "succeeded"]
