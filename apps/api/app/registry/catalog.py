from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.domain.models import Capability
from app.persistence.models import CapabilityRow


def default_seed() -> list[Capability]:
    fast_model = settings.mohalla_fast_model
    strong_model = settings.mohalla_strong_model
    return [
        Capability(
            id="general-fast",
            name="Mohalla Fast",
            purpose="Economical general assistant for simple goals",
            supported_tasks=["explain", "summarize", "code", "other"],
            cost_tier=1,
            latency_tier=1,
            quality_tier=1,
            provider_key="openai_compatible",
            model_id=fast_model,
            available=True,
            is_default=True,
        ),
        Capability(
            id="general-strong",
            name="Mohalla Strong",
            purpose="Higher-quality general assistant for demanding goals",
            supported_tasks=["explain", "summarize", "code", "other"],
            cost_tier=3,
            latency_tier=3,
            quality_tier=3,
            provider_key="openai_compatible",
            model_id=strong_model,
            available=True,
            is_default=False,
        ),
    ]


def row_to_capability(row: CapabilityRow) -> Capability:
    return Capability(
        id=row.id,
        name=row.name,
        purpose=row.purpose,
        supported_tasks=list(row.supported_tasks),
        cost_tier=row.cost_tier,
        latency_tier=row.latency_tier,
        quality_tier=row.quality_tier,
        provider_key=row.provider_key,
        model_id=row.model_id,
        available=row.available,
        is_default=row.is_default,
    )


def capabilities_from_rows(session: Session) -> list[Capability]:
    rows = session.scalars(select(CapabilityRow).order_by(CapabilityRow.id)).all()
    return [row_to_capability(row) for row in rows]


def seed_capabilities(session: Session) -> None:
    existing = session.scalars(select(CapabilityRow)).first()
    if existing is not None:
        return
    for capability in default_seed():
        session.add(
            CapabilityRow(
                id=capability.id,
                name=capability.name,
                purpose=capability.purpose,
                supported_tasks=capability.supported_tasks,
                cost_tier=capability.cost_tier,
                latency_tier=capability.latency_tier,
                quality_tier=capability.quality_tier,
                provider_key=capability.provider_key,
                model_id=capability.model_id,
                available=capability.available,
                is_default=capability.is_default,
            )
        )
    session.commit()
