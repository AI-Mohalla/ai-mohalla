from app.domain.models import Capability, Preference, TaskType, TaskUnderstanding
from app.orchestration.select import select_capability

FAST = Capability(
    id="general-fast",
    name="Mohalla Fast",
    purpose="cheap",
    supported_tasks=["explain", "summarize", "code", "other"],
    cost_tier=1,
    latency_tier=1,
    quality_tier=1,
    provider_key="mock",
    model_id="fast",
    is_default=True,
)

STRONG = Capability(
    id="general-strong",
    name="Mohalla Strong",
    purpose="quality",
    supported_tasks=["explain", "summarize", "code", "other"],
    cost_tier=3,
    latency_tier=3,
    quality_tier=3,
    provider_key="mock",
    model_id="strong",
)


def test_cost_preference_selects_fast_capability() -> None:
    chosen, reason = select_capability(
        [FAST, STRONG],
        Preference.COST,
        TaskUnderstanding(task_type=TaskType.OTHER),
    )
    assert chosen.id == "general-fast"
    assert "cost" in reason


def test_quality_preference_selects_strong_capability() -> None:
    chosen, reason = select_capability(
        [FAST, STRONG],
        Preference.QUALITY,
        TaskUnderstanding(task_type=TaskType.EXPLAIN),
    )
    assert chosen.id == "general-strong"
    assert "quality" in reason


def test_speed_preference_selects_fast_capability() -> None:
    chosen, _ = select_capability(
        [FAST, STRONG],
        Preference.SPEED,
        TaskUnderstanding(task_type=TaskType.SUMMARIZE),
    )
    assert chosen.id == "general-fast"
