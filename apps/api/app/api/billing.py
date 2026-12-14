"""Subscription checkout, credit packs, server-side payment verification, and idempotent webhooks."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import current_user, trusted_write
from app.api.records import owned
from app.billing.credits import grant_credits
from app.billing.gateway import PaymentGatewayError, SandboxPaymentGateway, get_payment_gateway
from app.billing.plans import list_active_credit_packs, list_active_plans
from app.billing.service import ensure_user_billing, get_billing_dashboard, reset_monthly_period
from app.config import settings
from app.domain.models import Preference
from app.orchestration.chat_pipeline import estimate_chat_plan
from app.persistence.database import get_session
from app.persistence.models import (
    CreditPackRow,
    PaymentRecordRow,
    SubscriptionPlanRow,
    UserRow,
    UserSubscriptionRow,
    WebhookEventRow,
)

billing_router = APIRouter(prefix="/v1/billing", tags=["Subscriptions & Billing"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ChatEstimateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)]
    preference: Preference = Preference.BALANCED


class PackCheckoutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pack_id: str = Field(min_length=1, max_length=32)


class SubscriptionCheckoutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plan_id: str = Field(min_length=1, max_length=32)


class PaymentVerifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payment_id: str = Field(min_length=1, max_length=36)
    gateway_order_id: str = Field(min_length=1, max_length=128)
    gateway_payment_id: str = Field(min_length=1, max_length=128)
    gateway_signature: str = Field(min_length=1, max_length=256)
    simulate_failure: bool = False


def _apply_verified_payment(db: Session, payment: PaymentRecordRow, gateway_payment_id: str) -> None:
    """Idempotently transition a payment to verified and fulfill credits or subscription."""
    changed = db.execute(
        update(PaymentRecordRow)
        .where(PaymentRecordRow.id == payment.id, PaymentRecordRow.status == "created")
        .values(
            status="verified",
            gateway_payment_id=gateway_payment_id,
            updated_at=_utcnow(),
        )
    )
    if changed.rowcount != 1:
        db.rollback()
        return
    db.commit()

    ensure_user_billing(db, payment.user_id)

    if payment.purpose == "credit_pack":
        pack = db.get(CreditPackRow, payment.reference_id)
        if pack is None:
            return
        grant_credits(
            db,
            payment.user_id,
            purchased_delta=pack.credits,
            tx_type="purchase",
            reference_type="payment",
            reference_id=payment.id,
            idempotency_key=f"pay:pack:{payment.id}",
            description=f"Purchased {pack.name} ({pack.credits} credits)",
        )
    elif payment.purpose == "subscription":
        plan = db.get(SubscriptionPlanRow, payment.reference_id)
        if plan is None:
            return
        now = _utcnow()
        sub = db.scalar(select(UserSubscriptionRow).where(UserSubscriptionRow.user_id == payment.user_id))
        if sub is not None:
            sub.plan_id = plan.id
            sub.status = "active"
            sub.gateway = payment.gateway
            sub.cancel_at_period_end = False
            sub.current_period_start = now
            sub.current_period_end = now + timedelta(days=30)
            sub.updated_at = now
            db.commit()

        grant_credits(
            db,
            payment.user_id,
            set_monthly_remaining=plan.monthly_credits,
            set_monthly_allowance=plan.monthly_credits,
            tx_type="grant_monthly",
            reference_type="payment",
            reference_id=payment.id,
            idempotency_key=f"pay:sub:{payment.id}",
            description=f"Activated {plan.name} plan ({plan.monthly_credits} monthly credits)",
        )


@billing_router.get("/dashboard")
def billing_dashboard(
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    return get_billing_dashboard(db, user.id)


@billing_router.post("/estimate/chat", dependencies=[Depends(trusted_write)])
def estimate_chat_cost(
    body: ChatEstimateIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    return estimate_chat_plan(db, user.id, body.content, body.preference)


@billing_router.post("/checkout/pack", status_code=201, dependencies=[Depends(trusted_write)])
async def checkout_pack(
    body: PackCheckoutIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    list_active_credit_packs(db)
    pack = db.get(CreditPackRow, body.pack_id)
    if pack is None or not pack.is_active:
        raise HTTPException(404, "Credit pack not found.")

    gateway = get_payment_gateway()
    try:
        order = await gateway.create_order(
            amount=pack.price_inr_paise,
            currency=pack.currency,
            receipt=f"pack_{pack.id}_{uuid4().hex[:8]}",
            notes={"user_id": user.id, "pack_id": pack.id, "purpose": "credit_pack"},
        )
    except PaymentGatewayError as exc:
        raise HTTPException(502, str(exc)) from exc

    payment = PaymentRecordRow(
        id=str(uuid4()),
        user_id=user.id,
        gateway=order.gateway,
        purpose="credit_pack",
        reference_id=pack.id,
        gateway_order_id=order.order_id,
        amount=order.amount,
        currency=order.currency,
        status="created",
        metadata_json={"pack_name": pack.name, "credits": pack.credits},
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    resp: dict[str, Any] = {
        "payment_id": payment.id,
        "gateway": order.gateway,
        "order_id": order.order_id,
        "amount": order.amount,
        "currency": order.currency,
        "key_id": order.key_id,
        "is_sandbox": order.is_sandbox,
        "item_name": pack.name,
        "credits": pack.credits,
    }
    if isinstance(gateway, SandboxPaymentGateway):
        sample_pay_id = f"pay_sandbox_{uuid4().hex[:14]}"
        resp["sandbox_checkout"] = {
            "gateway_payment_id": sample_pay_id,
            "gateway_signature": gateway.sign_sandbox_payment(
                order_id=order.order_id, payment_id=sample_pay_id
            ),
        }
    return resp


@billing_router.post("/checkout/subscription", status_code=201, dependencies=[Depends(trusted_write)])
async def checkout_subscription(
    body: SubscriptionCheckoutIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    list_active_plans(db)
    plan = db.get(SubscriptionPlanRow, body.plan_id)
    if plan is None or not plan.is_active:
        raise HTTPException(404, "Subscription plan not found.")

    sub, _, _ = ensure_user_billing(db, user.id)
    if plan.id == sub.plan_id and not sub.cancel_at_period_end:
        raise HTTPException(409, f"You are already on the {plan.name} plan.")

    # Downgrade to Free takes effect immediately without charging.
    if plan.price_inr_paise == 0:
        from app.persistence.models import CreditBalanceRow

        sub.plan_id = plan.id
        sub.cancel_at_period_end = False
        sub.gateway_subscription_id = None
        sub.updated_at = _utcnow()
        db.commit()
        bal = db.get(CreditBalanceRow, user.id)
        capped_monthly = min(bal.monthly_remaining, plan.monthly_credits) if bal else plan.monthly_credits
        grant_credits(
            db,
            user.id,
            set_monthly_remaining=capped_monthly,
            set_monthly_allowance=plan.monthly_credits,
            tx_type="plan_reset",
            reference_type="subscription",
            reference_id=sub.id,
            idempotency_key=f"downgrade:{sub.id}:{_utcnow().strftime('%Y%m%d%H%M%S')}",
            description=f"Switched to {plan.name} plan",
        )
        return {"immediate": True, "plan_id": plan.id, "dashboard": get_billing_dashboard(db, user.id)}

    gateway = get_payment_gateway()
    try:
        order = await gateway.create_order(
            amount=plan.price_inr_paise,
            currency="INR",
            receipt=f"sub_{plan.id}_{uuid4().hex[:8]}",
            notes={"user_id": user.id, "plan_id": plan.id, "purpose": "subscription"},
        )
    except PaymentGatewayError as exc:
        raise HTTPException(502, str(exc)) from exc

    payment = PaymentRecordRow(
        id=str(uuid4()),
        user_id=user.id,
        gateway=order.gateway,
        purpose="subscription",
        reference_id=plan.id,
        gateway_order_id=order.order_id,
        amount=order.amount,
        currency=order.currency,
        status="created",
        metadata_json={"plan_name": plan.name, "monthly_credits": plan.monthly_credits},
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    resp: dict[str, Any] = {
        "immediate": False,
        "payment_id": payment.id,
        "gateway": order.gateway,
        "order_id": order.order_id,
        "amount": order.amount,
        "currency": order.currency,
        "key_id": order.key_id,
        "is_sandbox": order.is_sandbox,
        "item_name": f"{plan.name} Subscription",
        "credits": plan.monthly_credits,
    }
    if isinstance(gateway, SandboxPaymentGateway):
        sample_pay_id = f"pay_sandbox_{uuid4().hex[:14]}"
        resp["sandbox_checkout"] = {
            "gateway_payment_id": sample_pay_id,
            "gateway_signature": gateway.sign_sandbox_payment(
                order_id=order.order_id, payment_id=sample_pay_id
            ),
        }
    return resp


@billing_router.post("/payments/verify", dependencies=[Depends(trusted_write)])
def verify_payment(
    body: PaymentVerifyIn,
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    payment = owned(db, PaymentRecordRow, body.payment_id, user.id)
    if payment.gateway_order_id != body.gateway_order_id:
        raise HTTPException(400, "Order ID mismatch.")

    if payment.status == "verified":
        return {"status": "verified", "already_verified": True, "dashboard": get_billing_dashboard(db, user.id)}

    if body.simulate_failure:
        if settings.payment_mode != "sandbox":
            raise HTTPException(400, "Simulated payment failure is only permitted in sandbox mode.")
        payment.status = "failed"
        payment.failure_reason = "Simulated sandbox payment failure"
        payment.updated_at = _utcnow()
        db.commit()
        raise HTTPException(402, "Payment failed in sandbox simulation.")

    gateway = get_payment_gateway()
    if payment.gateway != gateway.key:
        raise HTTPException(400, "Payment gateway mode changed; initiate a new checkout.")

    if not gateway.verify_payment_signature(
        order_id=body.gateway_order_id,
        payment_id=body.gateway_payment_id,
        signature=body.gateway_signature,
    ):
        payment.status = "failed"
        payment.failure_reason = "Invalid payment signature"
        payment.updated_at = _utcnow()
        db.commit()
        raise HTTPException(400, "Invalid payment signature.")

    _apply_verified_payment(db, payment, body.gateway_payment_id)
    return {"status": "verified", "already_verified": False, "dashboard": get_billing_dashboard(db, user.id)}


@billing_router.post("/subscription/cancel", dependencies=[Depends(trusted_write)])
def cancel_subscription(
    db: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> dict[str, Any]:
    sub, _, plan = ensure_user_billing(db, user.id)
    if plan.id == "free":
        raise HTTPException(400, "Free plan does not have a paid subscription to cancel.")
    sub.cancel_at_period_end = True
    sub.updated_at = _utcnow()
    db.commit()
    return {"status": "cancelled_at_period_end", "dashboard": get_billing_dashboard(db, user.id)}


@billing_router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_session),
) -> dict[str, str]:
    raw_body = await request.body()
    signature = request.headers.get("x-razorpay-signature") or ""
    gateway = get_payment_gateway()
    if not gateway.verify_webhook_signature(raw_body=raw_body, signature=signature):
        raise HTTPException(401, "Invalid webhook signature.")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(400, "Invalid JSON webhook payload.") from exc

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    event_id = (
        request.headers.get("x-razorpay-event-id")
        or str(payload.get("id") or "")
        or payload_hash
    )
    event_type = str(payload.get("event") or "unknown")

    event_row = WebhookEventRow(
        id=str(uuid4()),
        gateway=gateway.key,
        event_id=event_id,
        event_type=event_type,
        payload_hash=payload_hash,
        status="processed",
    )
    db.add(event_row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate_ignored"}

    entity = ((payload.get("payload") or {}).get("payment") or {}).get("entity") or {}
    order_id = entity.get("order_id")
    payment_id = entity.get("id")

    if event_type == "payment.captured" and order_id and payment_id:
        payment = db.scalar(select(PaymentRecordRow).where(PaymentRecordRow.gateway_order_id == order_id))
        if payment is not None:
            _apply_verified_payment(db, payment, str(payment_id))
    elif event_type == "payment.failed" and order_id:
        payment = db.scalar(select(PaymentRecordRow).where(PaymentRecordRow.gateway_order_id == order_id))
        if payment is not None and payment.status == "created":
            payment.status = "failed"
            payment.failure_reason = str(entity.get("error_description") or "Payment failed")
            payment.updated_at = _utcnow()
            db.commit()
    elif event_type == "refund.processed" and payment_id:
        payment = db.scalar(select(PaymentRecordRow).where(PaymentRecordRow.gateway_payment_id == str(payment_id)))
        if payment is not None:
            payment.status = "refunded"
            payment.updated_at = _utcnow()
            db.commit()
    elif event_type == "subscription.charged":
        sub_entity = ((payload.get("payload") or {}).get("subscription") or {}).get("entity") or {}
        sub_user_id = (sub_entity.get("notes") or {}).get("user_id")
        if sub_user_id and db.get(UserRow, sub_user_id) is not None:
            ensure_user_billing(db, sub_user_id)
            reset_monthly_period(db, sub_user_id)
    elif event_type in {"subscription.halted", "subscription.pending"}:
        sub_entity = ((payload.get("payload") or {}).get("subscription") or {}).get("entity") or {}
        sub_user_id = (sub_entity.get("notes") or {}).get("user_id")
        if sub_user_id:
            sub = db.scalar(select(UserSubscriptionRow).where(UserSubscriptionRow.user_id == sub_user_id))
            if sub is not None:
                sub.status = "past_due"
                sub.updated_at = _utcnow()
                db.commit()
    elif event_type == "subscription.cancelled":
        sub_entity = ((payload.get("payload") or {}).get("subscription") or {}).get("entity") or {}
        sub_user_id = (sub_entity.get("notes") or {}).get("user_id")
        if sub_user_id:
            sub = db.scalar(select(UserSubscriptionRow).where(UserSubscriptionRow.user_id == sub_user_id))
            if sub is not None:
                sub.cancel_at_period_end = True
                sub.updated_at = _utcnow()
                db.commit()

    return {"status": "processed"}
