"""Phase 2 foundation endpoints: plans, user usage summary, and safe runtime status."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.auth import current_user
from app.api.schemas import RuntimeStatusOut, SubscriptionPlanOut, UsageSummaryOut
from app.billing.plans import list_active_plans
from app.billing.service import get_usage_summary
from app.config import settings
from app.persistence.database import get_session
from app.persistence.models import UserRow

foundation_router = APIRouter(tags=["Workspace Foundation"])


@foundation_router.get("/v1/plans", response_model=list[SubscriptionPlanOut])
def get_plans(session: Session = Depends(get_session)) -> list[SubscriptionPlanOut]:
    rows = list_active_plans(session)
    return [
        SubscriptionPlanOut(
            id=row.id,
            name=row.name,
            description=row.description,
            monthly_credits=row.monthly_credits,
            price_inr_paise=row.price_inr_paise,
            features=list(row.features),
            limits=dict(row.limits),
        )
        for row in rows
    ]


@foundation_router.get("/v1/usage/summary", response_model=UsageSummaryOut)
def usage_summary(
    session: Session = Depends(get_session),
    user: UserRow = Depends(current_user),
) -> UsageSummaryOut:
    return UsageSummaryOut(**get_usage_summary(session, user.id))


@foundation_router.get("/v1/runtime/status", response_model=RuntimeStatusOut)
def runtime_status(user: UserRow = Depends(current_user)) -> RuntimeStatusOut:
    return RuntimeStatusOut(
        app_env=settings.app_env,
        provider_mode=settings.provider_mode,
        payment_mode=settings.payment_mode,
        providers={
            "openai_compatible": bool(settings.openai_api_key.strip()),
            "anthropic": bool(settings.anthropic_api_key.strip()),
            "gemini": bool(settings.gemini_api_key.strip()),
            "groq": bool(settings.groq_api_key.strip()),
        },
        workflow_limits={
            "max_iterations": settings.workflow_max_iterations,
            "max_execution_seconds": settings.workflow_max_execution_seconds,
        },
        payment_gateway_configured=bool(
            settings.razorpay_key_id.strip()
            and settings.razorpay_key_secret.strip()
            and settings.razorpay_webhook_secret.strip()
        ),
    )
