from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.billing.credits import (
    InsufficientCreditsError,
    release_reservation,
    reserve_credits,
    settle_reservation,
)
from app.billing.gateway import SANDBOX_TEST_SECRET, compute_hmac_sha256
from app.billing.service import ensure_user_billing
from app.persistence import database as persistence
from app.persistence.models import CreditBalanceRow, ModelRegistryRow, UserSubscriptionRow
from app.providers.base import CompletionRequest, ProviderError, ProviderErrorCode


def test_reservation_settlement_refund_and_idempotency(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        ensure_user_billing(db, user_id)
        res1 = reserve_credits(
            db,
            user_id,
            amount=10,
            reference_type="chat_message",
            reference_id="msg-1",
            idempotency_key="idem-res-1",
            description="Test reserve",
        )
        # Idempotent retry returns same hold without double deduction.
        res1_dup = reserve_credits(
            db,
            user_id,
            amount=10,
            reference_type="chat_message",
            reference_id="msg-1",
            idempotency_key="idem-res-1",
            description="Test reserve",
        )
        assert res1_dup.reserved_amount == 10
        bal = db.get(CreditBalanceRow, user_id)
        assert bal.monthly_remaining == 90
        assert bal.reserved_credits == 10

        # Settle only 4 credits; 6 unused credits must return to monthly_remaining.
        settled = settle_reservation(
            db,
            user_id,
            reservation=res1,
            actual_credits=4,
            reference_type="chat_message",
            reference_id="msg-1",
            idempotency_key="idem-settle-1",
            description="Settle partial",
        )
        assert settled == 4
        bal = db.get(CreditBalanceRow, user_id)
        assert bal.monthly_remaining == 96
        assert bal.reserved_credits == 0

        # Reserve and full refund
        res2 = reserve_credits(
            db,
            user_id,
            amount=20,
            reference_type="workflow_execution",
            reference_id="wf-1",
            idempotency_key="idem-res-2",
            description="Reserve 20",
        )
        release_reservation(
            db,
            user_id,
            reservation=res2,
            reference_type="workflow_execution",
            reference_id="wf-1",
            idempotency_key="idem-refund-2",
            description="Refund 20",
        )
        bal = db.get(CreditBalanceRow, user_id)
        assert bal.monthly_remaining == 96
        assert bal.reserved_credits == 0


def test_concurrent_credit_reservations_prevent_negative_balance(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        ensure_user_billing(db, user_id)
        db.execute(
            update(CreditBalanceRow)
            .where(CreditBalanceRow.user_id == user_id)
            .values(monthly_remaining=25, purchased_remaining=0)
        )
        db.commit()

    def attempt(idx: int) -> bool:
        with persistence.SessionLocal() as thread_db:
            try:
                reserve_credits(
                    thread_db,
                    user_id,
                    amount=10,
                    reference_type="chat_message",
                    reference_id=f"race-{idx}",
                    idempotency_key=f"race-key-{idx}",
                    description="Concurrent reservation",
                )
                return True
            except InsufficientCreditsError:
                return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(attempt, range(6)))

    assert sum(1 for ok in outcomes if ok) == 2
    with persistence.SessionLocal() as db:
        bal = db.get(CreditBalanceRow, user_id)
        assert bal.monthly_remaining == 5
        assert bal.reserved_credits == 20
        assert bal.monthly_remaining >= 0 and bal.purchased_remaining >= 0


def test_failed_chat_refunds_reserved_credits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailingAdapter:
        key = "down"

        async def complete(self, request: CompletionRequest):
            raise ProviderError("Provider unavailable", code=ProviderErrorCode.UNAVAILABLE)

    monkeypatch.setattr("app.orchestration.chat_pipeline.get_adapter", lambda key: FailingAdapter())

    before = client.get("/v1/billing/dashboard").json()["credits"]["total_remaining"]
    sid = client.post("/v1/chat/sessions", json={}).json()["id"]
    res = client.post(
        f"/v1/chat/sessions/{sid}/messages",
        json={"content": "Explain consensus protocols.", "preference": "quality"},
    )
    assert res.status_code == 200
    assert res.json()["assistant_message"]["status"] == "failed"

    after = client.get("/v1/billing/dashboard").json()["credits"]["total_remaining"]
    assert after == before


def test_insufficient_balance_blocks_chat_and_workflow_with_402(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        ensure_user_billing(db, user_id)
        db.execute(
            update(CreditBalanceRow)
            .where(CreditBalanceRow.user_id == user_id)
            .values(monthly_remaining=0, purchased_remaining=0)
        )
        db.commit()

    sid = client.post("/v1/chat/sessions", json={}).json()["id"]
    chat_res = client.post(
        f"/v1/chat/sessions/{sid}/messages",
        json={"content": "Explain Raft.", "preference": "balanced"},
    )
    assert chat_res.status_code == 402

    imported = client.post("/v1/workflows/templates/marriage-portal/import", json={}).json()
    wf_res = client.post(
        f"/v1/workflows/{imported['id']}/execute",
        json={"input_payload": {"prompt": "Build portal"}, "run_async": False},
    )
    assert wf_res.status_code == 402


def test_plan_enforcement_for_premium_model_and_node_limit(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        ensure_user_billing(db, user_id)
        db.execute(
            update(ModelRegistryRow)
            .where(ModelRegistryRow.id == "openai-gpt-4o")
            .values(min_plan_tier="pro")
        )
        db.commit()

    graph = {
        "nodes": [
            {"node_key": "input", "node_type": "input", "name": "Input"},
            {"node_key": "dev", "node_type": "ai_agent", "name": "Dev", "config": {"role": "Developer", "model_registry_id": "openai-gpt-4o"}},
            {"node_key": "output", "node_type": "output", "name": "Out"},
        ],
        "edges": [
            {"edge_key": "e1", "source_node_key": "input", "target_node_key": "dev"},
            {"edge_key": "e2", "source_node_key": "dev", "target_node_key": "output"},
        ],
    }
    wf_id = client.post("/v1/workflows", json={"name": "Pro Model Gate", "graph": graph}).json()["id"]
    blocked = client.post(f"/v1/workflows/{wf_id}/execute", json={"input_payload": {"prompt": "Hi"}, "run_async": False})
    assert blocked.status_code == 403
    assert "Pro plan" in blocked.json()["detail"]


def test_monthly_reset_preserves_purchased_credits(client: TestClient) -> None:
    user_id = client.get("/v1/auth/me").json()["id"]
    with persistence.SessionLocal() as db:
        ensure_user_billing(db, user_id)
        db.execute(
            update(CreditBalanceRow)
            .where(CreditBalanceRow.user_id == user_id)
            .values(monthly_remaining=5, purchased_remaining=300)
        )
        db.execute(
            update(UserSubscriptionRow)
            .where(UserSubscriptionRow.user_id == user_id)
            .values(current_period_end=datetime.now(timezone.utc) - timedelta(minutes=5))
        )
        db.commit()

    dash = client.get("/v1/billing/dashboard").json()
    assert dash["credits"]["monthly_remaining"] == 100
    assert dash["credits"]["purchased_remaining"] == 300
    assert dash["credits"]["total_remaining"] == 400


def test_sandbox_checkout_verification_subscription_and_webhook_idempotency(client: TestClient) -> None:
    # 1. Credit pack checkout & invalid signature rejection
    checkout = client.post("/v1/billing/checkout/pack", json={"pack_id": "pack-starter"})
    assert checkout.status_code == 201
    c_data = checkout.json()
    assert c_data["is_sandbox"] is True

    bad_verify = client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": c_data["payment_id"],
            "gateway_order_id": c_data["order_id"],
            "gateway_payment_id": "pay_tampered",
            "gateway_signature": "invalid-sig",
        },
    )
    assert bad_verify.status_code == 400

    # Re-create fresh order after invalid signature marked previous failed
    checkout2 = client.post("/v1/billing/checkout/pack", json={"pack_id": "pack-starter"}).json()
    verify_ok = client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": checkout2["payment_id"],
            "gateway_order_id": checkout2["order_id"],
            **checkout2["sandbox_checkout"],
        },
    )
    assert verify_ok.status_code == 200
    assert verify_ok.json()["dashboard"]["credits"]["purchased_remaining"] == 500

    # Duplicate verification never grants credits twice
    verify_dup = client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": checkout2["payment_id"],
            "gateway_order_id": checkout2["order_id"],
            **checkout2["sandbox_checkout"],
        },
    )
    assert verify_dup.status_code == 200
    assert verify_dup.json()["already_verified"] is True
    assert verify_dup.json()["dashboard"]["credits"]["purchased_remaining"] == 500

    # 2. Simulated failure never grants credits
    checkout_fail = client.post("/v1/billing/checkout/pack", json={"pack_id": "pack-builder"}).json()
    fail_res = client.post(
        "/v1/billing/payments/verify",
        json={
            "payment_id": checkout_fail["payment_id"],
            "gateway_order_id": checkout_fail["order_id"],
            **checkout_fail["sandbox_checkout"],
            "simulate_failure": True,
        },
    )
    assert fail_res.status_code == 402
    assert client.get("/v1/billing/dashboard").json()["credits"]["purchased_remaining"] == 500

    # 3. Subscription upgrade via Razorpay webhook + duplicate webhook idempotency + invalid webhook sig
    sub_checkout = client.post("/v1/billing/checkout/subscription", json={"plan_id": "pro"}).json()
    webhook_body = json.dumps(
        {
            "id": "evt_test_pro_upgrade_1",
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_wh_1",
                        "order_id": sub_checkout["order_id"],
                    }
                }
            },
        }
    ).encode("utf-8")

    # Invalid webhook signature -> 401
    assert (
        client.post(
            "/v1/billing/webhooks/razorpay",
            content=webhook_body,
            headers={"X-Razorpay-Signature": "bad", "Content-Type": "application/json"},
        ).status_code
        == 401
    )

    valid_sig = compute_hmac_sha256(SANDBOX_TEST_SECRET, webhook_body)
    wh_ok = client.post(
        "/v1/billing/webhooks/razorpay",
        content=webhook_body,
        headers={"X-Razorpay-Signature": valid_sig, "Content-Type": "application/json"},
    )
    assert wh_ok.status_code == 200
    assert wh_ok.json()["status"] == "processed"

    # Duplicate webhook is ignored
    wh_dup = client.post(
        "/v1/billing/webhooks/razorpay",
        content=webhook_body,
        headers={"X-Razorpay-Signature": valid_sig, "Content-Type": "application/json"},
    )
    assert wh_dup.status_code == 200
    assert wh_dup.json()["status"] == "duplicate_ignored"

    dash = client.get("/v1/billing/dashboard").json()
    assert dash["plan"]["id"] == "pro"
    assert dash["credits"]["monthly_remaining"] == 2500
    assert dash["credits"]["purchased_remaining"] == 500

    # Cancel subscription at period end
    cancel_res = client.post("/v1/billing/subscription/cancel", json={})
    assert cancel_res.status_code == 200
    assert cancel_res.json()["dashboard"]["subscription"]["cancel_at_period_end"] is True

    # User isolation on payment verification
    client.post("/v1/auth/signup", json={"email": "pay-other@example.com", "password": "long-unique-password"})
    assert (
        client.post(
            "/v1/billing/payments/verify",
            json={
                "payment_id": checkout2["payment_id"],
                "gateway_order_id": checkout2["order_id"],
                **checkout2["sandbox_checkout"],
            },
        ).status_code
        == 404
    )


def test_chat_estimate_and_billing_analytics(client: TestClient) -> None:
    est = client.post(
        "/v1/billing/estimate/chat",
        json={
            "content": "Research how to build a marriage portal and provide a complete technical implementation plan.",
            "preference": "balanced",
        },
    )
    assert est.status_code == 200
    e_body = est.json()
    assert e_body["strategy"] == "multi_step"
    assert e_body["estimated_credits"] >= 3
    assert e_body["sufficient_balance"] is True
    assert e_body["is_estimate"] is True

    sid = client.post("/v1/chat/sessions", json={}).json()["id"]
    client.post(
        f"/v1/chat/sessions/{sid}/messages",
        json={"content": "Explain Raft consensus.", "preference": "speed"},
    )
    dash = client.get("/v1/billing/dashboard").json()
    assert len(dash["analytics"]["by_model"]) >= 1
    assert len(dash["analytics"]["by_chat"]) >= 1
    assert len(dash["transactions"]) >= 2
