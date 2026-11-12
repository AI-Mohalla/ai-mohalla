from itertools import permutations, product

import pytest
from pydantic import ValidationError

from app.domain.models import Capability, Preference, TaskType, TaskUnderstanding
from app.domain.routing import EligibilityFailure
from app.orchestration.select import (
    POLICY_VERSION,
    NoAvailableCapabilitiesError,
    route_capabilities,
    select_capability,
)


def capability(identifier: str, **overrides) -> Capability:
    data = dict(
        id=identifier,
        name=identifier,
        purpose="Test capability",
        supported_tasks=["explain"],
        quality_tier=2,
        cost_tier=2,
        latency_tier=2,
        provider_key="mock",
        model_id="test",
    )
    data.update(overrides)
    return Capability(**data)


TASK = TaskUnderstanding(task_type=TaskType.EXPLAIN)


def test_unsupported_and_unavailable_candidates_are_excluded() -> None:
    decision = route_capabilities([
        capability("eligible"),
        capability("unsupported", supported_tasks=["code"], quality_tier=3),
        capability("unavailable", available=False, is_default=True),
    ], Preference.QUALITY, TASK)
    assert decision.selected_capability_id == "eligible"
    assert decision.ranked_capability_ids == ("eligible",)
    candidates = {item.capability_id: item for item in decision.candidates}
    assert candidates["unsupported"].rejection_reasons == (EligibilityFailure.UNSUPPORTED_TASK,)
    assert candidates["unavailable"].rejection_reasons == (EligibilityFailure.UNAVAILABLE,)
    for identifier in ["unsupported", "unavailable"]:
        assert candidates[identifier].score is None
        assert candidates[identifier].breakdown is None


@pytest.mark.parametrize("items", [[], [capability("offline", available=False)], [capability("wrong-task", supported_tasks=["code"], is_default=True)]])
def test_no_eligible_capability_fails_closed(items: list[Capability]) -> None:
    decision = route_capabilities(items, Preference.BALANCED, TASK)
    assert decision.selected_capability_id is None
    assert decision.ranked_capability_ids == ()
    with pytest.raises(NoAvailableCapabilitiesError):
        select_capability(items, Preference.BALANCED, TASK)


def test_multiple_rejection_reasons_are_preserved() -> None:
    decision = route_capabilities([capability("rejected", available=False, supported_tasks=[])], Preference.COST, TASK)
    assert set(decision.candidates[0].rejection_reasons) == {
        EligibilityFailure.UNAVAILABLE, EligibilityFailure.UNSUPPORTED_TASK,
    }


def test_other_remains_an_explicit_general_purpose_declaration() -> None:
    decision = route_capabilities([capability("general", supported_tasks=[" OTHER "])], Preference.BALANCED, TASK)
    assert decision.selected_capability_id == "general"


def test_unknown_task_does_not_use_a_specialist() -> None:
    decision = route_capabilities([capability("explain-only")], Preference.QUALITY, TaskUnderstanding(task_type=TaskType.OTHER))
    assert decision.selected_capability_id is None


def test_ties_do_not_depend_on_input_order() -> None:
    items = [capability("z"), capability("b"), capability("a")]
    decisions = [route_capabilities(list(order), Preference.BALANCED, TASK) for order in permutations(items)]
    assert all(decision == decisions[0] for decision in decisions)
    assert decisions[0].ranked_capability_ids == ("a", "b", "z")


def test_default_breaks_only_eligible_equal_score_ties() -> None:
    items = [capability("a"), capability("z", is_default=True)]
    assert route_capabilities(items, Preference.BALANCED, TASK).ranked_capability_ids == ("z", "a")
    items.append(capability("best", quality_tier=3))
    assert route_capabilities(items, Preference.QUALITY, TASK).selected_capability_id == "best"


def test_duplicate_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="unique"):
        route_capabilities([capability("duplicate"), capability("duplicate")], Preference.QUALITY, TASK)


@pytest.mark.parametrize("preference", list(Preference))
def test_scores_are_bounded_and_explainable_for_every_tier_combination(preference: Preference) -> None:
    for quality, cost, latency in product(range(1, 4), repeat=3):
        decision = route_capabilities([capability("test", quality_tier=quality, cost_tier=cost, latency_tier=latency)], preference, TASK)
        evaluation = decision.candidates[0]
        assert 0 <= evaluation.score <= 1
        assert evaluation.breakdown is not None
        assert evaluation.score == pytest.approx(sum(evaluation.breakdown.model_dump().values()))
        assert decision.policy_version == POLICY_VERSION
        assert POLICY_VERSION in decision.explanation


def test_worse_cost_and_latency_do_not_improve_a_fixed_quality_score() -> None:
    items = [capability("cheap-fast", cost_tier=1, latency_tier=1), capability("costly-slow", cost_tier=3, latency_tier=3)]
    for preference in Preference:
        decision = route_capabilities(items, preference, TASK)
        assert decision.ranked_capability_ids == ("cheap-fast", "costly-slow")


def test_decision_is_immutable_and_json_round_trips() -> None:
    decision = route_capabilities([capability("test")], Preference.QUALITY, TASK)
    assert type(decision).model_validate_json(decision.model_dump_json()) == decision
    with pytest.raises(ValidationError):
        decision.policy_version = "changed"
    with pytest.raises(ValidationError):
        decision.candidates[0].score = 0


@pytest.mark.parametrize("data", [
    {"capability_id": "bad", "eligible": True},
    {"capability_id": "bad", "eligible": False},
    {"capability_id": "bad", "eligible": False, "rejection_reasons": ["unavailable"], "score": 0.5},
    {"capability_id": "bad", "eligible": True, "score": 1, "breakdown": {"quality": 0, "cost": 0, "latency": 0}},
])
def test_inconsistent_candidate_records_are_rejected(data: dict) -> None:
    from app.domain.routing import CandidateEvaluation

    with pytest.raises(ValidationError):
        CandidateEvaluation.model_validate(data)


@pytest.mark.parametrize("selected,ranked", [("missing", ["test"]), (None, []), ("test", ["test", "test"])])
def test_inconsistent_routing_records_are_rejected(selected: str | None, ranked: list[str]) -> None:
    decision = route_capabilities([capability("test")], Preference.QUALITY, TASK)
    data = decision.model_dump()
    data.update(selected_capability_id=selected, ranked_capability_ids=ranked)
    with pytest.raises(ValidationError):
        type(decision).model_validate(data)
