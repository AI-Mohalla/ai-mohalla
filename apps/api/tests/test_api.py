import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from app.orchestration.pipeline import Orchestrator
from app.persistence import database as persistence
from app.persistence.models import CapabilityRow, RunRow
from app.providers.base import ProviderError


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_list_capabilities(client: TestClient) -> None:
    response = client.get("/v1/capabilities")
    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert names == {"Mohalla Fast", "Mohalla Strong"}


def test_cost_run_selects_fast_capability(client: TestClient) -> None:
    response = client.post(
        "/v1/runs",
        json={"goal": "Summarize this idea in one sentence.", "preference": "cost"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["trace"]["capability_name"] == "Mohalla Fast"
    assert "mock" in body["output"]


def test_quality_run_selects_strong_capability(client: TestClient) -> None:
    response = client.post(
        "/v1/runs",
        json={"goal": "Explain why orchestration matters.", "preference": "quality"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["trace"]["capability_name"] == "Mohalla Strong"


@pytest.mark.parametrize("goal", ["", " \t\n ", "x" * 20_001, None, 123])
def test_invalid_goal_is_rejected(client: TestClient, goal: object) -> None:
    response = client.post("/v1/runs", json={"goal": goal})
    assert response.status_code == 422
    with persistence.SessionLocal() as session:
        assert session.scalars(select(RunRow)).first() is None


def test_goal_is_trimmed_and_run_is_saved(client: TestClient) -> None:
    response = client.post("/v1/runs", json={"goal": "  Explain routing.  "})
    body = response.json()
    assert body["status"] == "succeeded"
    assert body["trace"]["provider_key"] == "mock"
    with persistence.SessionLocal() as session:
        saved = session.get(RunRow, body["run_id"])
        assert saved is not None
        assert saved.goal == "Explain routing."
        assert saved.preference == "balanced"
        assert saved.output == body["output"]


def test_invalid_preference_is_rejected(client: TestClient) -> None:
    assert client.post("/v1/runs", json={"goal": "Explain routing", "preference": "invalid"}).status_code == 422


def test_unavailable_registry_returns_and_saves_failed_run(client: TestClient) -> None:
    with persistence.SessionLocal() as session:
        session.execute(update(CapabilityRow).values(available=False))
        session.commit()
    response = client.post("/v1/runs", json={"goal": "Explain routing"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["trace"] is None
    assert "No capabilities are available" in body["error"]
    with persistence.SessionLocal() as session:
        assert session.get(RunRow, body["run_id"]).status == "failed"


def test_unknown_provider_is_a_saved_failure(client: TestClient) -> None:
    with persistence.SessionLocal() as session:
        session.execute(update(CapabilityRow).values(provider_key="not-configured"))
        session.commit()
    response = client.post("/v1/runs", json={"goal": "Explain routing"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "failed"
    assert "not configured" in body["error"]
    assert body["trace"]["capability_id"] == "general-fast"
    with persistence.SessionLocal() as session:
        assert session.get(RunRow, body["run_id"]).status == "failed"


@pytest.mark.parametrize("expected_error", [True, False])
def test_provider_failure_is_safe_and_persisted(client: TestClient, monkeypatch: pytest.MonkeyPatch, expected_error: bool) -> None:
    class FailingAdapter:
        key = "test-provider"

        async def complete(self, request):
            if expected_error:
                raise ProviderError("The model provider timed out. Please try again.")
            raise RuntimeError("sensitive-internal-detail")

    monkeypatch.setattr("app.orchestration.pipeline.get_adapter", lambda key: FailingAdapter())
    response = client.post("/v1/runs", json={"goal": "Explain routing"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "failed"
    assert body["output"] == ""
    assert "sensitive-internal-detail" not in response.text
    assert body["trace"]["provider_key"] == "test-provider"
    if expected_error:
        assert "timed out" in body["error"]
    with persistence.SessionLocal() as session:
        assert session.get(RunRow, body["run_id"]).error == body["error"]


def test_persistence_failure_returns_safe_503(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self, run):
        raise SQLAlchemyError("sensitive-database-details")

    monkeypatch.setattr(Orchestrator, "_persist", fail)
    response = client.post("/v1/runs", json={"goal": "Explain routing"})
    assert response.status_code == 503
    assert "sensitive-database-details" not in response.text
    assert "try again" in response.json()["detail"]


def test_unsupported_catalog_never_calls_provider(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    with persistence.SessionLocal() as session:
        session.execute(update(CapabilityRow).values(supported_tasks=["code"]))
        session.commit()

    def unexpected_provider_call(key):
        pytest.fail("Provider must not be resolved for an ineligible capability")

    monkeypatch.setattr("app.orchestration.pipeline.get_adapter", unexpected_provider_call)
    response = client.post("/v1/runs", json={"goal": "Explain orchestration"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "failed"
    assert body["trace"] is None
    with persistence.SessionLocal() as session:
        assert session.get(RunRow, body["run_id"]).status == "failed"


def test_missing_live_credentials_never_return_mock_success(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import settings
    monkeypatch.setattr(settings, "provider_mode", "live")
    response = client.post("/v1/runs", json={"goal": "Explain orchestration"})
    body = response.json()
    assert response.status_code == 200
    assert body["status"] == "failed"
    assert body["output"] == ""
    assert body["trace"]["provider_key"] == "openai_compatible"
