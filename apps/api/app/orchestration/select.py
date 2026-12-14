from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import Capability, ModelSpec, Preference, TaskUnderstanding
from app.domain.routing import (
    CandidateEvaluation,
    EligibilityFailure,
    RoutingDecision,
    ScoreBreakdown,
)

POLICY_VERSION = "tier-routing-v1"
MODEL_POLICY_VERSION = "model-routing-v2"
# Tuple order is quality, cost, latency. Changing semantics requires a new version.
_WEIGHTS: dict[Preference, tuple[float, float, float]] = {
    Preference.QUALITY: (3.0, 0.5, 0.5),
    Preference.SPEED: (0.5, 0.5, 3.0),
    Preference.COST: (0.5, 3.0, 0.5),
    Preference.BALANCED: (1.0, 1.0, 1.0),
}


class NoAvailableCapabilitiesError(ValueError):
    pass


def _evaluate(
    capability: Capability, preference: Preference, understanding: TaskUnderstanding
) -> CandidateEvaluation:
    rejected = []
    if not capability.available:
        rejected.append(EligibilityFailure.UNAVAILABLE)
    supported = {task.strip().casefold() for task in capability.supported_tasks}
    # Existing catalog convention: "other" explicitly declares general-purpose support.
    if understanding.task_type.value not in supported and "other" not in supported:
        rejected.append(EligibilityFailure.UNSUPPORTED_TASK)
    if rejected:
        return CandidateEvaluation(
            capability_id=capability.id,
            eligible=False,
            rejection_reasons=tuple(rejected),
        )

    quality_weight, cost_weight, latency_weight = _WEIGHTS[preference]
    total = quality_weight + cost_weight + latency_weight
    breakdown = ScoreBreakdown(
        quality=quality_weight * (capability.quality_tier - 1) / (2 * total),
        cost=cost_weight * (3 - capability.cost_tier) / (2 * total),
        latency=latency_weight * (3 - capability.latency_tier) / (2 * total),
    )
    return CandidateEvaluation(
        capability_id=capability.id,
        eligible=True,
        score=breakdown.quality + breakdown.cost + breakdown.latency,
        breakdown=breakdown,
    )


def route_capabilities(
    capabilities: list[Capability],
    preference: Preference,
    understanding: TaskUnderstanding,
    *, registry_revision: str | None = None,
) -> RoutingDecision:
    """Pure, deterministic baseline: filter, score and explain every candidate.

    Metadata tiers are proxies, not observed quality, monetary cost or confidence.
    No provider is called and no state is written by this policy.
    """
    by_id = {item.id: item for item in capabilities}
    if len(by_id) != len(capabilities):
        raise ValueError("Capability IDs must be unique when routing.")
    evaluations = tuple(
        _evaluate(capability, preference, understanding)
        for capability in sorted(capabilities, key=lambda item: item.id)
    )
    def ranking_key(item: CandidateEvaluation) -> tuple[float, bool, str]:
        assert item.score is not None  # Domain validation requires scores for eligible entries.
        return -item.score, not by_id[item.capability_id].is_default, item.capability_id

    ranked = sorted(
        (item for item in evaluations if item.eligible),
        key=ranking_key,
    )
    selected = ranked[0] if ranked else None
    if selected is None:
        explanation = "No capabilities are available for this task. Please try again later."
    else:
        capability = by_id[selected.capability_id]
        explanation = (
            f"Task type '{understanding.task_type.value}' with preference '{preference.value}' "
            f"selected '{capability.name}' "
            f"(quality={capability.quality_tier}, cost={capability.cost_tier}, "
            f"latency={capability.latency_tier}; policy={POLICY_VERSION}, "
            f"weighted score={selected.score:.3f})."
        )
    return RoutingDecision(
        policy_version=POLICY_VERSION,
        registry_revision=registry_revision,
        task_type=understanding.task_type,
        preference=preference,
        selected_capability_id=selected.capability_id if selected else None,
        ranked_capability_ids=tuple(item.capability_id for item in ranked),
        candidates=evaluations,
        explanation=explanation,
    )


def select_capability(
    capabilities: list[Capability],
    preference: Preference,
    understanding: TaskUnderstanding,
    *, registry_revision: str | None = None,
) -> tuple[Capability, str]:
    """Compatibility boundary used by the existing single-attempt pipeline."""
    decision = route_capabilities(capabilities, preference, understanding, registry_revision=registry_revision)
    if decision.selected_capability_id is None:
        raise NoAvailableCapabilitiesError(decision.explanation)
    chosen = next(item for item in capabilities if item.id == decision.selected_capability_id)
    return chosen, decision.explanation


class ModelCandidateResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    model_registry_id: str
    model_name: str
    provider_key: str
    model_id: str
    eligible: bool
    rejection_reasons: tuple[str, ...] = ()
    score: float | None = Field(default=None, ge=0, le=1)
    capability_fit: float | None = None


class ModelRoutingDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    policy_version: str = MODEL_POLICY_VERSION
    task_type: str
    complexity: str
    preference: str
    selected_model_registry_id: str | None
    ranked_model_ids: tuple[str, ...]
    candidates: tuple[ModelCandidateResult, ...]
    explanation: str


_MODEL_WEIGHTS: dict[Preference, tuple[float, float, float, float]] = {
    # quality, cost, latency, capability_fit
    Preference.QUALITY: (3.0, 0.4, 0.4, 1.4),
    Preference.SPEED: (0.6, 0.6, 3.0, 1.0),
    Preference.COST: (0.5, 3.0, 0.6, 1.0),
    Preference.BALANCED: (1.2, 1.0, 1.0, 1.3),
}


def route_models(
    models: list[ModelSpec],
    preference: Preference,
    understanding: TaskUnderstanding,
    *,
    required_context: int = 0,
    require_tools: bool = False,
    configured_providers: set[str] | None = None,
) -> ModelRoutingDecision:
    """Score centralized ModelRegistry entries by capability fit, context, and preference."""
    by_id = {m.id: m for m in models}
    if len(by_id) != len(models):
        raise ValueError("Model registry IDs must be unique when routing.")

    evaluations: list[ModelCandidateResult] = []
    q_w, c_w, l_w, f_w = _MODEL_WEIGHTS[preference]
    total_w = q_w + c_w + l_w + f_w

    for model in sorted(models, key=lambda m: m.id):
        rejections: list[str] = []
        if not model.available:
            rejections.append("unavailable")
        if configured_providers is not None and model.provider_key not in configured_providers:
            rejections.append("provider_not_configured")
        supported = {t.strip().casefold() for t in model.supported_tasks}
        if understanding.task_type.value not in supported and "other" not in supported:
            rejections.append("unsupported_task")
        if model.context_window < required_context:
            rejections.append("insufficient_context_window")
        if require_tools and not model.supports_tools:
            rejections.append("tools_unsupported")

        if rejections:
            evaluations.append(
                ModelCandidateResult(
                    model_registry_id=model.id,
                    model_name=model.name,
                    provider_key=model.provider_key,
                    model_id=model.model_id,
                    eligible=False,
                    rejection_reasons=tuple(rejections),
                )
            )
            continue

        strengths = {s.strip().casefold() for s in model.strengths}
        if understanding.task_type.value in strengths:
            fit = 1.0
        elif understanding.task_type.value in supported:
            fit = 0.6
        else:
            fit = 0.3

        q_score = (model.quality_tier - 1) / 2
        c_score = (3 - model.cost_tier) / 2
        l_score = (3 - model.latency_tier) / 2
        score = round((q_w * q_score + c_w * c_score + l_w * l_score + f_w * fit) / total_w, 4)

        evaluations.append(
            ModelCandidateResult(
                model_registry_id=model.id,
                model_name=model.name,
                provider_key=model.provider_key,
                model_id=model.model_id,
                eligible=True,
                score=score,
                capability_fit=fit,
            )
        )

    def _rank_key(item: ModelCandidateResult) -> tuple[float, bool, float, str]:
        assert item.score is not None
        spec = by_id[item.model_registry_id]
        return (
            -item.score,
            not spec.is_default,
            spec.input_cost_per_1m_usd + spec.output_cost_per_1m_usd,
            item.model_registry_id,
        )

    ranked = sorted((e for e in evaluations if e.eligible), key=_rank_key)
    selected = ranked[0] if ranked else None
    if selected is None:
        explanation = "No registered models meet the availability and task requirements."
    else:
        spec = by_id[selected.model_registry_id]
        fit_label = (
            f"specialized for '{understanding.task_type.value}'"
            if understanding.task_type.value in {s.casefold() for s in spec.strengths}
            else f"supports '{understanding.task_type.value}'"
        )
        explanation = (
            f"Classified as '{understanding.task_type.value}' ({understanding.complexity.value}) "
            f"with priority '{preference.value}'; selected {spec.name} ({spec.provider_key}/{spec.model_id}) "
            f"because it {fit_label} with quality={spec.quality_tier}/3, cost={spec.cost_tier}/3, "
            f"latency={spec.latency_tier}/3 (score={selected.score:.3f}, policy={MODEL_POLICY_VERSION})."
        )

    return ModelRoutingDecision(
        policy_version=MODEL_POLICY_VERSION,
        task_type=understanding.task_type.value,
        complexity=understanding.complexity.value,
        preference=preference.value,
        selected_model_registry_id=selected.model_registry_id if selected else None,
        ranked_model_ids=tuple(item.model_registry_id for item in ranked),
        candidates=tuple(evaluations),
        explanation=explanation,
    )
