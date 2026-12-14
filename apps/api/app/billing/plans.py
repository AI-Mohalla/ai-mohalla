"""Backend-configurable subscription plans and credit pack catalogs."""
from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.persistence.models import CreditPackRow, SubscriptionPlanRow


@dataclass(frozen=True)
class PlanDefinition:
    id: str
    name: str
    description: str
    monthly_credits: int
    price_inr_paise: int
    features: list[str]
    limits: dict
    sort_order: int


@dataclass(frozen=True)
class CreditPackDefinition:
    id: str
    name: str
    description: str
    credits: int
    price_inr_paise: int
    currency: str
    expiry_days: int | None
    sort_order: int


DEFAULT_PLANS: tuple[PlanDefinition, ...] = (
    PlanDefinition(
        id="free",
        name="Free",
        description="Starter access for automatic Chat orchestration and exploring workflows.",
        monthly_credits=100,
        price_inr_paise=0,
        features=[
            "100 monthly starter credits",
            "Automatic Chat Mode orchestration",
            "Starter model access",
            "Up to 10 workflow nodes & 15 monthly runs",
        ],
        limits={
            "max_workflow_nodes": 10,
            "max_monthly_workflows": 15,
            "max_concurrency": 1,
            "history_days": 30,
            "model_tier": "basic",
            "priority_execution": False,
        },
        sort_order=1,
    ),
    PlanDefinition(
        id="pro",
        name="Pro",
        description="Higher monthly credits, advanced models, and multi-agent Developer Mode workflows.",
        monthly_credits=2500,
        price_inr_paise=99900,
        features=[
            "2,500 monthly orchestration credits",
            "Access to all advanced reasoning & coding models",
            "Complex multi-agent workflows (up to 25 nodes)",
            "Up to 3 concurrent workflow executions & extended history",
        ],
        limits={
            "max_workflow_nodes": 25,
            "max_monthly_workflows": 250,
            "max_concurrency": 3,
            "history_days": 180,
            "model_tier": "advanced",
            "priority_execution": False,
        },
        sort_order=2,
    ),
    PlanDefinition(
        id="team",
        name="Team / Power",
        description="High-volume orchestration, shared workflows, and priority execution concurrency.",
        monthly_credits=10000,
        price_inr_paise=299900,
        features=[
            "10,000 monthly orchestration credits",
            "All models & priority execution queue",
            "Large workflows (up to 60 nodes) & template sharing",
            "Up to 10 concurrent executions & full audit history",
        ],
        limits={
            "max_workflow_nodes": 60,
            "max_monthly_workflows": 2000,
            "max_concurrency": 10,
            "history_days": 365,
            "model_tier": "all",
            "priority_execution": True,
        },
        sort_order=3,
    ),
)

DEFAULT_CREDIT_PACKS: tuple[CreditPackDefinition, ...] = (
    CreditPackDefinition(
        id="pack-starter",
        name="Starter Top-Up",
        description="500 additional credits for burst Chat or Developer Mode runs.",
        credits=500,
        price_inr_paise=24900,
        currency="INR",
        expiry_days=365,
        sort_order=1,
    ),
    CreditPackDefinition(
        id="pack-builder",
        name="Builder Pack",
        description="2,000 additional credits suited for multi-agent workflow testing.",
        credits=2000,
        price_inr_paise=79900,
        currency="INR",
        expiry_days=365,
        sort_order=2,
    ),
    CreditPackDefinition(
        id="pack-scale",
        name="Power Scale Pack",
        description="7,500 additional credits for sustained production orchestration.",
        credits=7500,
        price_inr_paise=249900,
        currency="INR",
        expiry_days=None,
        sort_order=3,
    ),
)


def seed_plans(session: Session) -> None:
    """Populate subscription_plans and credit_packs only when empty so operator edits are preserved."""
    if session.scalars(select(SubscriptionPlanRow)).first() is None:
        for plan in DEFAULT_PLANS:
            session.add(
                SubscriptionPlanRow(
                    id=plan.id,
                    name=plan.name,
                    description=plan.description,
                    monthly_credits=plan.monthly_credits,
                    price_inr_paise=plan.price_inr_paise,
                    features=plan.features,
                    limits=plan.limits,
                    is_active=True,
                    sort_order=plan.sort_order,
                )
            )
        session.commit()
    seed_credit_packs(session)


def seed_credit_packs(session: Session) -> None:
    if session.scalars(select(CreditPackRow)).first() is not None:
        return
    for pack in DEFAULT_CREDIT_PACKS:
        session.add(
            CreditPackRow(
                id=pack.id,
                name=pack.name,
                description=pack.description,
                credits=pack.credits,
                price_inr_paise=pack.price_inr_paise,
                currency=pack.currency,
                expiry_days=pack.expiry_days,
                is_active=True,
                sort_order=pack.sort_order,
            )
        )
    session.commit()


def list_active_plans(session: Session) -> list[SubscriptionPlanRow]:
    seed_plans(session)
    return list(
        session.scalars(
            select(SubscriptionPlanRow)
            .where(SubscriptionPlanRow.is_active == True)  # noqa: E712
            .order_by(SubscriptionPlanRow.sort_order, SubscriptionPlanRow.id)
        ).all()
    )


def list_active_credit_packs(session: Session) -> list[CreditPackRow]:
    seed_credit_packs(session)
    return list(
        session.scalars(
            select(CreditPackRow)
            .where(CreditPackRow.is_active == True)  # noqa: E712
            .order_by(CreditPackRow.sort_order, CreditPackRow.id)
        ).all()
    )
