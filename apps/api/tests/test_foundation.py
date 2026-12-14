from fastapi.testclient import TestClient
import pytest

from app.config import Settings


def test_plans_endpoint_lists_configurable_plans(client: TestClient) -> None:
    response = client.get("/v1/plans")
    assert response.status_code == 200
    plans = response.json()
    assert [p["id"] for p in plans] == ["free", "pro", "team"]
    assert plans[0]["monthly_credits"] > 0
    assert plans[1]["monthly_credits"] > plans[0]["monthly_credits"]
    assert plans[2]["monthly_credits"] > plans[1]["monthly_credits"]


def test_usage_summary_provisions_free_plan_and_records_runs(client: TestClient) -> None:
    summary_res = client.get("/v1/usage/summary")
    assert summary_res.status_code == 200
    assert summary_res.headers["cache-control"] == "no-store"
    summary = summary_res.json()
    assert summary["plan"]["id"] == "free"
    assert summary["subscription"]["status"] == "active"
    assert summary["subscription"]["gateway"] == "sandbox"
    assert summary["credits"]["total_remaining"] == summary["plan"]["monthly_credits"]
    assert summary["usage"]["total_runs"] == 0

    run_res = client.post("/v1/runs", json={"goal": "Explain Phase 2 foundation"})
    assert run_res.status_code == 200
    assert run_res.json()["status"] == "succeeded"

    after = client.get("/v1/usage/summary").json()
    assert after["usage"]["total_runs"] == 1
    assert len(after["recent_usage"]) == 1
    assert after["recent_usage"][0]["source_type"] == "run"
    assert after["recent_usage"][0]["provider_key"] == "mock"


def test_usage_summary_and_runtime_status_require_auth_and_hide_secrets(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "openai_api_key", "sk-secret-openai-value")
    monkeypatch.setattr(settings, "razorpay_key_secret", "rzp-secret-value")

    status_res = client.get("/v1/runtime/status")
    assert status_res.status_code == 200
    assert status_res.headers["cache-control"] == "no-store"
    body = status_res.json()
    assert body["provider_mode"] == "mock"
    assert body["payment_mode"] == "sandbox"
    assert body["providers"]["openai_compatible"] is True
    assert body["payment_gateway_configured"] is False
    assert "sk-secret-openai-value" not in status_res.text
    assert "rzp-secret-value" not in status_res.text

    client.cookies.clear()
    assert client.get("/v1/usage/summary").status_code == 401
    assert client.get("/v1/runtime/status").status_code == 401


def test_live_payment_mode_requires_razorpay_credentials() -> None:
    with pytest.raises(ValueError, match="RAZORPAY"):
        Settings(
            _env_file=None,
            payment_mode="live",
        ).validate_runtime()
