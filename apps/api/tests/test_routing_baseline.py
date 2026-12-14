"""Characterization, not a quality benchmark: freeze the legacy policy behavior."""
import pytest

from app.domain.models import Preference
from app.orchestration.select import route_capabilities
from app.orchestration.understand import understand_task
from app.registry.catalog import default_seed


@pytest.mark.parametrize("goal,category,note_prefix", [
    ("Summarize this paper", "summarize", "primary=summarize | complexity=simple | multi_step=false | signals=lead:summarize:summarize"),
    ("TL;DR: the meeting notes", "summarize", "primary=summarize | complexity=simple | multi_step=false | signals=lead:summarize:tl;dr"),
    ("Sum up the report", "summarize", "primary=summarize | complexity=simple | multi_step=false | signals=lead:summarize:sum up"),
    ("Summarize and explain this Python function", "summarize", "primary=summarize | complexity=moderate | multi_step=false | secondary=code,explain"),
    ("Implement a sorting function", "code", "primary=code | complexity=simple | multi_step=false | signals=lead:code:implement"),
    ("Explain this SQL query", "explain", "primary=explain | complexity=simple | multi_step=false | signals=lead:explain:explain"),
    ("Fix this bug", "code", "primary=code | complexity=simple | multi_step=false | signals=sig:code:bug"),
    ("What is gravity?", "explain", "primary=explain | complexity=simple | multi_step=false | signals=lead:explain:what is"),
    ("How does a battery work?", "explain", "primary=explain | complexity=simple | multi_step=false | signals=lead:explain:how does"),
    ("  EXPLAIN rainbows  ", "explain", "primary=explain | complexity=simple | multi_step=false | signals=lead:explain:explain"),
    ("Write a birthday greeting", "writing", "primary=writing | complexity=simple | multi_step=false | signals=lead:writing:write"),
    ("Translate hello into Hindi", "other", "primary=other | complexity=simple | multi_step=false"),
])
@pytest.mark.parametrize("preference,chosen,name,tiers,score", [
    (Preference.QUALITY, "general-strong", "Mohalla Strong", "quality=3, cost=3, latency=3", "0.750"),
    (Preference.SPEED, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.875"),
    (Preference.COST, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.875"),
    (Preference.BALANCED, "general-fast", "Mohalla Fast", "quality=1, cost=1, latency=1", "0.667"),
])
def test_legacy_goal_to_decision(goal, category, note_prefix, preference, chosen, name, tiers, score):
    understanding = understand_task(goal)
    assert understanding.task_type.value == category
    assert understanding.notes.startswith(note_prefix)
    decision = route_capabilities(default_seed(), preference, understanding)
    assert decision.selected_capability_id == chosen
    assert decision.explanation == (
        f"Task type '{category}' with preference '{preference.value}' selected '{name}' "
        f"({tiers}; policy=tier-routing-v1, weighted score={score})."
    )
