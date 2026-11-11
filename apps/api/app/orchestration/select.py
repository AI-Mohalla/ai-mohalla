from app.domain.models import Capability, Preference, TaskUnderstanding

_WEIGHTS: dict[Preference, dict[str, float]] = {
    Preference.QUALITY: {"quality": 3.0, "cost": 0.5, "latency": 0.5},
    Preference.SPEED: {"quality": 0.5, "cost": 0.5, "latency": 3.0},
    Preference.COST: {"quality": 0.5, "cost": 3.0, "latency": 0.5},
    Preference.BALANCED: {"quality": 1.0, "cost": 1.0, "latency": 1.0},
}


class NoAvailableCapabilitiesError(ValueError):
    pass


def _task_fit(capability: Capability, understanding: TaskUnderstanding) -> float:
    supported = {item.lower() for item in capability.supported_tasks}
    if understanding.task_type.value in supported or "other" in supported:
        return 1.0
    return 0.3


def _score(capability: Capability, preference: Preference, understanding: TaskUnderstanding) -> float:
    weights = _WEIGHTS[preference]
    quality = capability.quality_tier
    cost = 4 - capability.cost_tier
    latency = 4 - capability.latency_tier
    base = (
        weights["quality"] * quality
        + weights["cost"] * cost
        + weights["latency"] * latency
    )
    return base * _task_fit(capability, understanding)


def select_capability(
    capabilities: list[Capability],
    preference: Preference,
    understanding: TaskUnderstanding,
) -> tuple[Capability, str]:
    available = [item for item in capabilities if item.available]
    if not available:
        raise NoAvailableCapabilitiesError("No capabilities are available. Please try again later.")

    ranked = sorted(
        available,
        key=lambda item: _score(item, preference, understanding),
        reverse=True,
    )
    chosen = ranked[0]
    default = next((item for item in available if item.is_default), available[0])
    if _score(chosen, preference, understanding) <= 0:
        chosen = default

    reason = (
        f"Task type '{understanding.task_type.value}' with preference '{preference.value}' "
        f"selected '{chosen.name}' "
        f"(quality={chosen.quality_tier}, cost={chosen.cost_tier}, latency={chosen.latency_tier})."
    )
    return chosen, reason
