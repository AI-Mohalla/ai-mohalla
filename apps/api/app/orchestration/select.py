from app.domain.models import Capability, Preference, TaskUnderstanding
from app.domain.routing import (
    CandidateEvaluation,
    EligibilityFailure,
    RoutingDecision,
    ScoreBreakdown,
)

POLICY_VERSION = "tier-routing-v1"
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
