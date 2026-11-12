import pytest
from pydantic import ValidationError

from app.domain.models import Capability, Preference, TaskType, TaskUnderstanding
from app.domain.registry import build_registry_snapshot
from app.orchestration.select import route_capabilities


def entry(identifier="test", **overrides) -> Capability:
    data = dict(id=identifier, name=identifier, purpose="Test", supported_tasks=["other"],
                quality_tier=1, cost_tier=1, latency_tier=1, provider_key="openai_compatible", model_id="test-model")
    data.update(overrides)
    return Capability(**data)


def test_snapshot_is_order_independent_and_normalizes_tasks() -> None:
    first = build_registry_snapshot([entry("b"), entry("a", supported_tasks=[" CODE ", "other", "code"])])
    second = build_registry_snapshot([entry("a", supported_tasks=["other", "code"]), entry("b")])
    assert first == second
    assert first.capabilities[0].supported_tasks == ("code", "other")


def test_metadata_changes_produce_a_new_revision_without_mutating_snapshot() -> None:
    mutable = entry()
    snapshot = build_registry_snapshot([mutable])
    mutable.model_id = "new-model"
    mutable.supported_tasks.append("code")
    assert snapshot.capabilities[0].model_id == "test-model"
    assert snapshot.capabilities[0].supported_tasks == ("other",)
    assert build_registry_snapshot([mutable]).revision != snapshot.revision
    with pytest.raises(ValidationError):
        snapshot.capabilities[0].model_id = "changed"


def test_credentials_are_not_part_of_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings
    snapshot = build_registry_snapshot([entry()])
    monkeypatch.setattr(settings, "openai_api_key", "private-test-credential")
    assert snapshot == build_registry_snapshot([entry()])
    assert "private-test-credential" not in snapshot.model_dump_json()
    assert snapshot.evidence_source == "configured_tiers"


def test_registry_revision_can_be_attached_to_routing_decision() -> None:
    snapshot = build_registry_snapshot([entry()])
    decision = route_capabilities(list(snapshot.capabilities), Preference.COST,
                                  TaskUnderstanding(task_type=TaskType.OTHER), registry_revision=snapshot.revision)
    assert decision.registry_revision == snapshot.revision


def test_duplicate_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="unique"):
        build_registry_snapshot([entry(), entry()])


def test_tampered_snapshot_is_rejected_on_deserialization() -> None:
    snapshot = build_registry_snapshot([entry()])
    data = snapshot.model_dump()
    data["capabilities"][0]["model_id"] = "tampered"
    with pytest.raises(ValidationError, match="does not match"):
        type(snapshot).model_validate(data)
