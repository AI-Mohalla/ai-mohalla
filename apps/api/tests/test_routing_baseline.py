"""Characterization, not a quality benchmark: freeze the legacy policy behavior."""
import pytest

from app.domain.models import Preference
from app.orchestration.select import route_capabilities
from app.orchestration.understand import understand_task
from app.registry.catalog import default_seed


@pytest.mark.parametrize("goal,category,note", [
    ("Summarize this paper", "summarize", "keyword:summarize"),
    ("TL;DR: the meeting notes", "summarize", "keyword:summarize"),
    ("Sum up the report", "summarize", "keyword:summarize"),
    ("Summarize and explain this Python function", "summarize", "keyword:summarize"),
    ("Implement a sorting function", "code", "keyword:code"),
    ("Explain this SQL query", "code", "keyword:code"),
    ("Fix this bug", "code", "keyword:code"),
    ("What is gravity?", "explain", "keyword:explain"),
    ("How does a battery work?", "explain", "keyword:explain"),
    ("  EXPLAIN rainbows  ", "explain", "keyword:explain"),
    ("Write a birthday greeting", "other", "heuristic:default"),
    ("Translate hello into Hindi", "other", "heuristic:default"),
])
@pytest.mark.parametrize("preference,chosen,name,tiers,score", [
    (Preference.QUALITY, "general-strong", "Mohalla Strong", "quality=3, cost=3, latency=3", "0.750"),
    (Preference.SPEED, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.875"),
    (Preference.COST, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.875"),
    (Preference.BALANCED, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.667"),
])
def test_legacy_goal_to_decision(goal, category, note, preference, chosen, name, tiers, score):
    understanding = understand_task(goal)
    assert understanding.task_type.value == category
    assert understanding.notes == note
    decision = route_capabilities(default_seed(), preference, understanding)
    assert decision.selected_capability_id == chosen
    assert decision.explanation == (
        f"Task type '{category}' with preference '{preference.value}' selected '{name}' "
        f"({tiers}; policy=tier-routing-v1, weighted score={score})."
    )
