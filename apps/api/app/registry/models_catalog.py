"""Centralized model registry catalog with capabilities, context windows, pricing, and modalities."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import ModelSpec
from app.persistence.models import ModelRegistryRow


def default_model_registry() -> list[ModelSpec]:
    return [
        ModelSpec(
            id="openai-gpt-4o-mini",
            name="GPT-4o Mini",
            provider_key="openai_compatible",
            model_id="gpt-4o-mini",
            description="Economical low-latency generalist for everyday explanations, summaries, and quick coding.",
            supported_tasks=["explain", "summarize", "code", "writing", "analysis", "other"],
            strengths=["summarize", "explain", "other"],
            modalities=["text", "vision"],
            context_window=128_000,
            supports_tools=True,
            input_cost_per_1m_usd=0.15,
            output_cost_per_1m_usd=0.60,
            avg_latency_ms=850,
            quality_tier=2,
            cost_tier=1,
            latency_tier=1,
            min_plan_tier="free",
            available=True,
            is_default=True,
        ),
        ModelSpec(
            id="openai-gpt-4o",
            name="GPT-4o",
            provider_key="openai_compatible",
            model_id="gpt-4o",
            description="High-capability flagship model for software engineering, synthesis, and structured output.",
            supported_tasks=["explain", "summarize", "code", "architecture", "analysis", "writing", "research", "other"],
            strengths=["code", "writing", "analysis"],
            modalities=["text", "vision"],
            context_window=128_000,
            supports_tools=True,
            input_cost_per_1m_usd=2.50,
            output_cost_per_1m_usd=10.00,
            avg_latency_ms=1900,
            quality_tier=3,
            cost_tier=3,
            latency_tier=2,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
        ModelSpec(
            id="anthropic-claude-sonnet",
            name="Claude 3.5 Sonnet",
            provider_key="anthropic",
            model_id="claude-3-5-sonnet-latest",
            description="Precision coding, system architecture, and nuanced long-form technical writing.",
            supported_tasks=["explain", "summarize", "code", "architecture", "analysis", "writing", "research", "other"],
            strengths=["architecture", "code", "writing"],
            modalities=["text", "vision"],
            context_window=200_000,
            supports_tools=True,
            input_cost_per_1m_usd=3.00,
            output_cost_per_1m_usd=15.00,
            avg_latency_ms=2100,
            quality_tier=3,
            cost_tier=3,
            latency_tier=2,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
        ModelSpec(
            id="anthropic-claude-haiku",
            name="Claude 3.5 Haiku",
            provider_key="anthropic",
            model_id="claude-3-5-haiku-latest",
            description="Responsive lightweight assistant suited for rapid drafting, editing, and summaries.",
            supported_tasks=["explain", "summarize", "writing", "other"],
            strengths=["writing", "summarize"],
            modalities=["text"],
            context_window=200_000,
            supports_tools=True,
            input_cost_per_1m_usd=0.80,
            output_cost_per_1m_usd=4.00,
            avg_latency_ms=950,
            quality_tier=2,
            cost_tier=2,
            latency_tier=1,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
        ModelSpec(
            id="gemini-2.5-flash",
            name="Gemini 2.5 Flash",
            provider_key="gemini",
            model_id="gemini-2.5-flash",
            description="Ultra-fast 1M-context model optimized for rapid synthesis, research triage, and low cost.",
            supported_tasks=["explain", "summarize", "research", "analysis", "code", "other"],
            strengths=["summarize", "research", "analysis"],
            modalities=["text", "vision", "audio", "pdf"],
            context_window=1_000_000,
            supports_tools=True,
            input_cost_per_1m_usd=0.10,
            output_cost_per_1m_usd=0.40,
            avg_latency_ms=650,
            quality_tier=2,
            cost_tier=1,
            latency_tier=1,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
        ModelSpec(
            id="gemini-2.5-pro",
            name="Gemini 2.5 Pro",
            provider_key="gemini",
            model_id="gemini-2.5-pro",
            description="Deep reasoning and million-token context model for complex research and architecture.",
            supported_tasks=["explain", "summarize", "research", "architecture", "analysis", "code", "writing", "other"],
            strengths=["research", "analysis", "architecture"],
            modalities=["text", "vision", "audio", "pdf"],
            context_window=1_000_000,
            supports_tools=True,
            input_cost_per_1m_usd=1.25,
            output_cost_per_1m_usd=10.00,
            avg_latency_ms=2600,
            quality_tier=3,
            cost_tier=2,
            latency_tier=3,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
    ]


def row_to_model_spec(row: ModelRegistryRow) -> ModelSpec:
    return ModelSpec(
        id=row.id,
        name=row.name,
        provider_key=row.provider_key,
        model_id=row.model_id,
        description=row.description,
        supported_tasks=list(row.supported_tasks),
        strengths=list(row.strengths),
        modalities=list(row.modalities),
        context_window=row.context_window,
        supports_tools=row.supports_tools,
        input_cost_per_1m_usd=row.input_cost_per_1m_usd,
        output_cost_per_1m_usd=row.output_cost_per_1m_usd,
        avg_latency_ms=row.avg_latency_ms,
        quality_tier=row.quality_tier,
        cost_tier=row.cost_tier,
        latency_tier=row.latency_tier,
        min_plan_tier=row.min_plan_tier,
        available=row.available,
        is_default=row.is_default,
    )


def seed_model_registry(session: Session) -> None:
    existing = session.scalars(select(ModelRegistryRow)).first()
    if existing is not None:
        return
    for spec in default_model_registry():
        session.add(ModelRegistryRow(**spec.model_dump()))
    session.commit()


def models_from_rows(session: Session) -> list[ModelSpec]:
    rows = session.scalars(select(ModelRegistryRow).order_by(ModelRegistryRow.id)).all()
    if not rows:
        seed_model_registry(session)
        rows = session.scalars(select(ModelRegistryRow).order_by(ModelRegistryRow.id)).all()
    return [row_to_model_spec(row) for row in rows]
