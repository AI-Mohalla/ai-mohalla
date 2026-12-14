"""Unified subscription lifecycle, monthly resets, plan enforcement, and usage/billing analytics."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.billing.credits import grant_credits
from app.billing.plans import list_active_credit_packs, list_active_plans, seed_plans
from app.config import settings
from app.domain.models import ModelSpec
from app.persistence.models import (
    ChatMessageRow,
    ChatSessionRow,
    CreditBalanceRow,
    CreditTransactionRow,
    ExperimentRow,
    PaymentRecordRow,
    RunRow,
    SubscriptionPlanRow,
    UsageRecordRow,
    UserSubscriptionRow,
    WorkflowExecutionRow,
    WorkflowRow,
)

PLAN_RANK = {"free": 0, "pro": 1, "team": 2}


class PlanLimitError(ValueError):
    """Raised when an operation exceeds the user's active subscription plan limits."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def is_model_allowed_for_plan(plan: SubscriptionPlanRow, model: ModelSpec) -> bool:
    user_rank = PLAN_RANK.get(plan.id, 0)
    req_rank = PLAN_RANK.get(model.min_plan_tier, 0)
    return user_rank >= req_rank


def ensure_user_billing(
    db: Session, user_id: str
) -> tuple[UserSubscriptionRow, CreditBalanceRow, SubscriptionPlanRow]:
    """Ensure user has an active subscription, initialized credit balance, and up-to-date period reset."""
    seed_plans(db)
    free_plan = db.get(SubscriptionPlanRow, "free")
    if free_plan is None:
        free_plan = db.scalars(select(SubscriptionPlanRow).order_by(SubscriptionPlanRow.sort_order)).first()
    assert free_plan is not None

    now = _utcnow()
    subscription = db.scalar(
        select(UserSubscriptionRow).where(UserSubscriptionRow.user_id == user_id)
    )
    if subscription is None:
        subscription = UserSubscriptionRow(
            id=str(uuid4()),
            user_id=user_id,
            plan_id=free_plan.id,
            status="active",
            gateway=settings.payment_mode,
            current_period_start=now,
            current_period_end=now + timedelta(days=30),
        )
        db.add(subscription)
        db.flush()

    balance = db.get(CreditBalanceRow, user_id)
    if balance is None:
        plan = db.get(SubscriptionPlanRow, subscription.plan_id) or free_plan
        balance = CreditBalanceRow(
            user_id=user_id,
            monthly_remaining=plan.monthly_credits,
            purchased_remaining=0,
            reserved_credits=0,
            monthly_allowance=plan.monthly_credits,
            last_reset_at=now,
            updated_at=now,
        )
        db.add(balance)
        db.add(
            CreditTransactionRow(
                id=str(uuid4()),
                user_id=user_id,
                tx_type="grant_monthly",
                amount=plan.monthly_credits,
                monthly_delta=plan.monthly_credits,
                purchased_delta=0,
                reserved_delta=0,
                balance_after=plan.monthly_credits,
                reference_type="subscription",
                reference_id=subscription.id,
                idempotency_key=f"init:{subscription.id}",
                description=f"Initial {plan.name} plan credit allowance",
            )
        )
        db.commit()

    plan = db.get(SubscriptionPlanRow, subscription.plan_id) or free_plan
    if _as_utc(subscription.current_period_end) <= now:
        subscription, balance, plan = reset_monthly_period(db, user_id)
    return subscription, balance, plan


def reset_monthly_period(
    db: Session, user_id: str
) -> tuple[UserSubscriptionRow, CreditBalanceRow, SubscriptionPlanRow]:
    """Reset monthly credits for a new billing cycle while preserving purchased credits."""
    now = _utcnow()
    subscription = db.scalar(select(UserSubscriptionRow).where(UserSubscriptionRow.user_id == user_id))
    assert subscription is not None
    if subscription.cancel_at_period_end and subscription.plan_id != "free":
        subscription.plan_id = "free"
        subscription.cancel_at_period_end = False
        subscription.gateway_subscription_id = None
        subscription.status = "active"

    plan = db.get(SubscriptionPlanRow, subscription.plan_id)
    assert plan is not None
    period_key = now.strftime("%Y%m%d%H%M%S")
    subscription.current_period_start = now
    subscription.current_period_end = now + timedelta(days=30)
    subscription.updated_at = now
    db.commit()

    grant_credits(
        db,
        user_id,
        set_monthly_remaining=plan.monthly_credits,
        set_monthly_allowance=plan.monthly_credits,
        tx_type="plan_reset",
        reference_type="subscription",
        reference_id=subscription.id,
        idempotency_key=f"reset:{subscription.id}:{period_key}",
        description=f"Monthly credit reset for {plan.name} plan",
    )
    balance = db.get(CreditBalanceRow, user_id)
    assert balance is not None
    return subscription, balance, plan


def enforce_plan_workflow_limits(db: Session, user_id: str, node_count: int, *, check_execution: bool = False) -> SubscriptionPlanRow:
    _, _, plan = ensure_user_billing(db, user_id)
    limits = plan.limits or {}
    max_nodes = int(limits.get("max_workflow_nodes") or 10)
    if node_count > max_nodes:
        raise PlanLimitError(
            f"Your {plan.name} plan supports up to {max_nodes} nodes per workflow (got {node_count})."
        )
    if check_execution:
        max_conc = int(limits.get("max_concurrency") or 1)
        active_count = db.scalar(
            select(func.count())
            .select_from(WorkflowExecutionRow)
            .where(
                WorkflowExecutionRow.user_id == user_id,
                WorkflowExecutionRow.status.in_(["pending", "running"]),
            )
        ) or 0
        if active_count >= max_conc:
            raise PlanLimitError(
                f"Your {plan.name} plan allows {max_conc} concurrent workflow execution(s). Wait for active work or upgrade."
            )

        max_monthly = int(limits.get("max_monthly_workflows") or 15)
        month_start = _utcnow() - timedelta(days=30)
        monthly_count = db.scalar(
            select(func.count())
            .select_from(WorkflowExecutionRow)
            .where(
                WorkflowExecutionRow.user_id == user_id,
                WorkflowExecutionRow.created_at >= month_start,
            )
        ) or 0
        if monthly_count >= max_monthly:
            raise PlanLimitError(
                f"Your {plan.name} plan allows up to {max_monthly} workflow executions per 30 days."
            )
    return plan


def record_usage(
    db: Session,
    *,
    user_id: str,
    source_type: str,
    source_id: str,
    provider_key: str,
    model_id: str,
    input_tokens: int | None,
    output_tokens: int | None,
    estimated_provider_cost_usd: float = 0.0,
    estimated_credits: int = 0,
    credits_charged: int = 0,
    workflow_execution_id: str | None = None,
    node_key: str | None = None,
    is_finalized: bool = True,
) -> UsageRecordRow:
    row = UsageRecordRow(
        id=str(uuid4()),
        user_id=user_id,
        source_type=source_type,
        source_id=source_id,
        provider_key=provider_key,
        model_id=model_id,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_provider_cost_usd=estimated_provider_cost_usd,
        estimated_credits=estimated_credits,
        credits_charged=credits_charged,
        workflow_execution_id=workflow_execution_id,
        node_key=node_key,
        is_finalized=is_finalized,
    )
    db.add(row)
    db.commit()
    return row


def get_usage_summary(db: Session, user_id: str) -> dict:
    subscription, balance, plan = ensure_user_billing(db, user_id)

    total_runs = db.scalar(
        select(func.count()).select_from(RunRow).where(RunRow.user_id == user_id)
    ) or 0
    total_comparisons = db.scalar(
        select(func.count()).select_from(ExperimentRow).where(ExperimentRow.user_id == user_id)
    ) or 0
    totals = db.execute(
        select(
            func.coalesce(func.sum(UsageRecordRow.input_tokens), 0),
            func.coalesce(func.sum(UsageRecordRow.output_tokens), 0),
            func.coalesce(func.sum(UsageRecordRow.credits_charged), 0),
        ).where(UsageRecordRow.user_id == user_id)
    ).one()

    recent_records = db.scalars(
        select(UsageRecordRow)
        .where(UsageRecordRow.user_id == user_id)
        .order_by(UsageRecordRow.created_at.desc())
        .limit(15)
    ).all()

    return {
        "plan": {
            "id": plan.id,
            "name": plan.name,
            "description": plan.description,
            "monthly_credits": plan.monthly_credits,
            "price_inr_paise": plan.price_inr_paise,
            "features": list(plan.features),
            "limits": dict(plan.limits),
        },
        "subscription": {
            "id": subscription.id,
            "status": subscription.status,
            "gateway": subscription.gateway,
            "cancel_at_period_end": subscription.cancel_at_period_end,
            "current_period_start": subscription.current_period_start,
            "current_period_end": subscription.current_period_end,
        },
        "credits": {
            "monthly_remaining": balance.monthly_remaining,
            "purchased_remaining": balance.purchased_remaining,
            "reserved_credits": balance.reserved_credits,
            "total_remaining": balance.monthly_remaining + balance.purchased_remaining,
            "monthly_allowance": balance.monthly_allowance,
            "last_reset_at": balance.last_reset_at,
        },
        "usage": {
            "total_runs": int(total_runs),
            "total_comparisons": int(total_comparisons),
            "total_input_tokens": int(totals[0] or 0),
            "total_output_tokens": int(totals[1] or 0),
            "total_credits_used": int(totals[2] or 0),
        },
        "recent_usage": [
            {
                "id": r.id,
                "source_type": r.source_type,
                "source_id": r.source_id,
                "provider_key": r.provider_key,
                "model_id": r.model_id,
                "input_tokens": r.input_tokens,
                "output_tokens": r.output_tokens,
                "estimated_provider_cost_usd": r.estimated_provider_cost_usd,
                "estimated_credits": r.estimated_credits,
                "credits_charged": r.credits_charged,
                "is_finalized": r.is_finalized,
                "created_at": r.created_at,
            }
            for r in recent_records
        ],
        "runtime": {
            "provider_mode": settings.provider_mode,
            "payment_mode": settings.payment_mode,
        },
    }


def get_billing_dashboard(db: Session, user_id: str) -> dict:
    summary = get_usage_summary(db, user_id)

    # Model-wise consumption
    model_rows = db.execute(
        select(
            UsageRecordRow.model_id,
            UsageRecordRow.provider_key,
            func.count(UsageRecordRow.id),
            func.coalesce(func.sum(UsageRecordRow.input_tokens), 0),
            func.coalesce(func.sum(UsageRecordRow.output_tokens), 0),
            func.coalesce(func.sum(UsageRecordRow.credits_charged), 0),
        )
        .where(UsageRecordRow.user_id == user_id)
        .group_by(UsageRecordRow.model_id, UsageRecordRow.provider_key)
        .order_by(func.sum(UsageRecordRow.credits_charged).desc())
    ).all()

    # Chat-wise consumption
    chat_rows = db.execute(
        select(
            ChatSessionRow.id,
            ChatSessionRow.title,
            func.count(ChatMessageRow.id),
            func.coalesce(func.sum(ChatMessageRow.credits_used), 0),
        )
        .join(ChatMessageRow, ChatMessageRow.session_id == ChatSessionRow.id)
        .where(ChatSessionRow.user_id == user_id, ChatMessageRow.role == "assistant")
        .group_by(ChatSessionRow.id, ChatSessionRow.title)
        .order_by(func.sum(ChatMessageRow.credits_used).desc())
        .limit(10)
    ).all()

    # Workflow-wise consumption
    wf_rows = db.execute(
        select(
            WorkflowRow.id,
            WorkflowRow.name,
            func.count(WorkflowExecutionRow.id),
            func.coalesce(func.sum(WorkflowExecutionRow.total_credits), 0),
        )
        .join(WorkflowExecutionRow, WorkflowExecutionRow.workflow_id == WorkflowRow.id)
        .where(WorkflowExecutionRow.user_id == user_id)
        .group_by(WorkflowRow.id, WorkflowRow.name)
        .order_by(func.sum(WorkflowExecutionRow.total_credits).desc())
        .limit(10)
    ).all()

    transactions = db.scalars(
        select(CreditTransactionRow)
        .where(CreditTransactionRow.user_id == user_id)
        .order_by(CreditTransactionRow.created_at.desc())
        .limit(25)
    ).all()

    payments = db.scalars(
        select(PaymentRecordRow)
        .where(PaymentRecordRow.user_id == user_id)
        .order_by(PaymentRecordRow.created_at.desc())
        .limit(20)
    ).all()

    plans = list_active_plans(db)
    packs = list_active_credit_packs(db)

    return {
        **summary,
        "analytics": {
            "by_model": [
                {
                    "model_id": r[0],
                    "provider_key": r[1],
                    "calls": int(r[2]),
                    "input_tokens": int(r[3] or 0),
                    "output_tokens": int(r[4] or 0),
                    "credits": int(r[5] or 0),
                }
                for r in model_rows
            ],
            "by_chat": [
                {
                    "session_id": r[0],
                    "title": r[1],
                    "turns": int(r[2]),
                    "credits": int(r[3] or 0),
                }
                for r in chat_rows
            ],
            "by_workflow": [
                {
                    "workflow_id": r[0],
                    "name": r[1],
                    "executions": int(r[2]),
                    "credits": int(r[3] or 0),
                }
                for r in wf_rows
            ],
        },
        "transactions": [
            {
                "id": t.id,
                "tx_type": t.tx_type,
                "amount": t.amount,
                "balance_after": t.balance_after,
                "reference_type": t.reference_type,
                "reference_id": t.reference_id,
                "description": t.description,
                "created_at": t.created_at,
            }
            for t in transactions
        ],
        "payments": [
            {
                "id": p.id,
                "gateway": p.gateway,
                "purpose": p.purpose,
                "reference_id": p.reference_id,
                "gateway_order_id": p.gateway_order_id,
                "gateway_payment_id": p.gateway_payment_id,
                "amount": p.amount,
                "currency": p.currency,
                "status": p.status,
                "failure_reason": p.failure_reason,
                "created_at": p.created_at,
            }
            for p in payments
        ],
        "plans": [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "monthly_credits": p.monthly_credits,
                "price_inr_paise": p.price_inr_paise,
                "features": list(p.features),
                "limits": dict(p.limits),
            }
            for p in plans
        ],
        "credit_packs": [
            {
                "id": pk.id,
                "name": pk.name,
                "description": pk.description,
                "credits": pk.credits,
                "price_inr_paise": pk.price_inr_paise,
                "currency": pk.currency,
                "expiry_days": pk.expiry_days,
            }
            for pk in packs
        ],
    }
