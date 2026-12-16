"""Centralized model registry catalog with capabilities, context windows, pricing, and modalities."""
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import DEFAULT_GEMINI_MODEL
from app.domain.models import ModelSpec
from app.persistence.models import ModelRegistryRow, UserProviderConfigRow
from app.providers.gemini import GEMINI_REASONING_MODEL
from app.providers.groq import DEFAULT_GROQ_MODEL


def groq_model_specs() -> list[ModelSpec]:
    return [
        ModelSpec(
            id="groq-gpt-oss-20b",
            name="GPT-OSS 20B (Groq)",
            provider_key="groq",
            model_id=DEFAULT_GROQ_MODEL,
            description="Fast text model for everyday explanations, summaries, and coding.",
            supported_tasks=["explain", "summarize", "code", "writing", "analysis", "other"],
            strengths=["explain", "summarize", "other"],
            modalities=["text"],
            context_window=131_072,
            supports_tools=True,
            input_cost_per_1m_usd=0.17,
            output_cost_per_1m_usd=0.36,
            avg_latency_ms=800,
            quality_tier=2,
            cost_tier=1,
            latency_tier=1,
            min_plan_tier="free",
        ),
        ModelSpec(
            id="groq-gpt-oss-120b",
            name="GPT-OSS 120B (Groq)",
            provider_key="groq",
            model_id="openai/gpt-oss-120b",
            description="Text reasoning model for analysis, coding, and architecture.",
            supported_tasks=["explain", "summarize", "code", "writing", "analysis", "architecture", "research", "other"],
            strengths=["analysis", "architecture", "code"],
            modalities=["text"],
            context_window=131_072,
            supports_tools=True,
            input_cost_per_1m_usd=0.33,
            output_cost_per_1m_usd=0.71,
            avg_latency_ms=1500,
            quality_tier=3,
            cost_tier=2,
            latency_tier=2,
            min_plan_tier="free",
        ),
    ]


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
            name="Claude Sonnet 4",
            provider_key="anthropic",
            model_id="claude-sonnet-4-20250514",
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
            model_id="claude-3-5-haiku-20241022",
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
            name="Gemini 3.5 Flash-Lite",
            provider_key="gemini",
            model_id=DEFAULT_GEMINI_MODEL,
            description="Ultra-fast 1M-context model optimized for rapid synthesis, research triage, and low cost.",
            supported_tasks=["explain", "summarize", "research", "analysis", "code", "other"],
            strengths=["summarize", "research", "analysis"],
            modalities=["text", "vision", "audio", "pdf"],
            context_window=1_000_000,
            supports_tools=True,
            input_cost_per_1m_usd=0.30,
            output_cost_per_1m_usd=2.50,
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
            name="Gemini 3.8 Flash",
            provider_key="gemini",
            model_id=GEMINI_REASONING_MODEL,
            description="Deep reasoning and million-token context model for complex research and architecture.",
            supported_tasks=["explain", "summarize", "research", "architecture", "analysis", "code", "writing", "other"],
            strengths=["research", "analysis", "architecture"],
            modalities=["text", "vision", "audio", "pdf"],
            context_window=1_000_000,
            supports_tools=True,
            input_cost_per_1m_usd=1.50,
            output_cost_per_1m_usd=7.50,
            avg_latency_ms=2600,
            quality_tier=3,
            cost_tier=2,
            latency_tier=3,
            min_plan_tier="free",
            available=True,
            is_default=False,
        ),
        *groq_model_specs(),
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
    existing_targets = {
        (provider_key, registry_id): model_id
        for provider_key, registry_id, model_id in session.execute(
            select(ModelRegistryRow.provider_key, ModelRegistryRow.id, ModelRegistryRow.model_id)
        )
    }
    existing_ids = {registry_id for _, registry_id in existing_targets}
    defaults = default_model_registry()
    # Backfill Groq on existing installations and preserve other catalog entries.
    missing = [
        spec for spec in defaults
        if spec.id not in existing_ids and (not existing_ids or spec.provider_key == "groq")
    ]
    if missing:
        session.add_all(ModelRegistryRow(**spec.model_dump()) for spec in missing)

    # Saved workflows reference registry IDs. Update the Gemini targets in place.
    retired = [
        spec for spec in defaults
        if spec.provider_key == "gemini" and existing_targets.get(("gemini", spec.id)) == spec.id
    ]
    for spec in retired:
        session.execute(
            update(ModelRegistryRow)
            .where(
                ModelRegistryRow.id == spec.id,
                ModelRegistryRow.provider_key == spec.provider_key,
                ModelRegistryRow.model_id == spec.id,
            )
            .values(
                model_id=spec.model_id,
                name=spec.name,
                input_cost_per_1m_usd=spec.input_cost_per_1m_usd,
                output_cost_per_1m_usd=spec.output_cost_per_1m_usd,
            )
        )

    if missing or retired:
        session.commit()


def models_from_rows(session: Session) -> list[ModelSpec]:
    rows = session.scalars(select(ModelRegistryRow).order_by(ModelRegistryRow.id)).all()
    if not rows:
        seed_model_registry(session)
        rows = session.scalars(select(ModelRegistryRow).order_by(ModelRegistryRow.id)).all()
    return [row_to_model_spec(row) for row in rows]


def models_for_user(session: Session, user_id: str | None) -> list[ModelSpec]:
    """Return shared registry models plus any user-registered Ollama / custom models."""
    base_models = models_from_rows(session)
    if not user_id:
        return base_models
    known_ids = {m.id for m in base_models}
    configs = session.scalars(
        select(UserProviderConfigRow).where(
            UserProviderConfigRow.user_id == user_id,
            UserProviderConfigRow.is_enabled.is_(True),
        )
    ).all()
    extras: list[ModelSpec] = []
    for cfg in configs:
        if not cfg.custom_models:
            continue
        for raw in cfg.custom_models:
            model_id = str(raw.get("model_id") if isinstance(raw, dict) else raw).strip()
            if not model_id:
                continue
            spec_id = f"{cfg.provider_key}:{model_id}"
            if spec_id in known_ids:
                continue
            known_ids.add(spec_id)
            label = (
                str(raw.get("name") or model_id)
                if isinstance(raw, dict)
                else model_id
            )
            is_local = cfg.provider_key == "ollama"
            extras.append(
                ModelSpec(
                    id=spec_id,
                    name=f"{label} (Local Ollama)" if is_local else label,
                    provider_key=cfg.provider_key,
                    model_id=model_id,
                    description=(
                        f"Local Ollama model running at {cfg.base_url or '127.0.0.1:11434'}."
                        if is_local
                        else f"User-configured {cfg.provider_key} model."
                    ),
                    supported_tasks=["explain", "summarize", "code", "architecture", "analysis", "writing", "research", "other"],
                    strengths=["code", "analysis", "other"] if "coder" in model_id.lower() or "code" in model_id.lower() else ["explain", "other"],
                    modalities=["text"],
                    context_window=32_000,
                    supports_tools=False,
                    input_cost_per_1m_usd=0.0 if is_local else 1.0,
                    output_cost_per_1m_usd=0.0 if is_local else 3.0,
                    avg_latency_ms=1100,
                    quality_tier=2,
                    cost_tier=1,
                    latency_tier=2,
                    min_plan_tier="free",
                    available=True,
                    is_default=False,
                )
            )
    return base_models + extras
