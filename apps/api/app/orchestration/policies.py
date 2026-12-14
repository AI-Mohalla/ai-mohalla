"""Pure policies: frozen inputs, explicit exclusions and reproducible ranking."""
import random
import re
from typing import Literal
from pydantic import Field
from app.domain.catalog import Frozen, FactsCatalog, facts_for, digest
from app.domain.models import Preference, TaskUnderstanding
from app.domain.registry import RegistrySnapshot
from app.orchestration.select import route_capabilities
from app.orchestration.understand import understand_task

WEIGHTS = {
    "quality": (0.70, 0.15, 0.15), "speed": (0.20, 0.10, 0.70),
    "cost": (0.20, 0.70, 0.10), "balanced": (0.40, 0.30, 0.30),
}


class RoutingOptions(Frozen):
    policy: Literal["legacy_rules", "catalog_aware", "cheapest"] = "catalog_aware"
    allowed_capabilities: tuple[str, ...] | None = None
    allow_training: bool = True
    require_json_mode: bool = False
    max_output_tokens: int = Field(default=2048, ge=1, le=4096)
    max_estimated_cost_usd: float | None = Field(default=None, gt=0, le=100)
    max_attempts: int = Field(default=1, ge=1, le=4)
    deadline_seconds: float = Field(default=60, gt=0, le=120)


class PolicyContext(Frozen):
    goal: str
    preference: Preference
    category: str
    input_tokens: int = Field(ge=0)
    requires_json: bool = False
    execution_mode: Literal["mock", "live"] = "mock"
    configured_providers: tuple[str, ...]
    options: RoutingOptions = Field(default_factory=RoutingOptions)


def predicted_category(goal: str) -> str:
    text = goal.casefold()
    if "json" in text or "extract" in text:
        return "extraction_json"
    if any(word in text for word in ("classify", "classification", "label", "sentiment")):
        return "classification"
    if any(word in text for word in ("calculate", "solve", "compute")) or re.search(r"\d\s*[+*/−-]\s*\d", text):
        return "math"
    return understand_task(goal).task_type.value


def make_context(goal, preference, configured_providers, options=None, execution_mode="mock"):
    return PolicyContext(goal=goal, preference=preference, category=predicted_category(goal),
        input_tokens=(len(goal.encode("utf-8")) + 3)//4 + 64,
        requires_json=options.require_json_mode if options else False, execution_mode=execution_mode, configured_providers=tuple(sorted(configured_providers)),
        options=options or RoutingOptions())


def route_policy(context: PolicyContext, registry: RegistrySnapshot, facts: FactsCatalog, policy: str | None = None) -> dict:
    policy = policy or context.options.policy
    if policy not in {"catalog_aware", "legacy_rules", "cheapest"} and not policy.startswith(("always:", "random:")):
        raise ValueError("Unknown routing policy")
    rows, eligible = [], []
    for c in registry.capabilities:
        f = facts_for(c, facts)
        reasons, warnings = [], []
        if not c.available: reasons.append("unavailable")
        if c.provider_key not in context.configured_providers: reasons.append("provider_not_configured")
        if context.options.allowed_capabilities is not None and c.id not in context.options.allowed_capabilities: reasons.append("not_allowed")
        legacy_task = understand_task(context.goal).task_type.value
        if "other" not in c.supported_tasks and context.category not in c.supported_tasks and legacy_task not in c.supported_tasks: reasons.append("unsupported_task")
        if context.requires_json and f.json_mode is not True: reasons.append("json_support_unverified")
        if not context.options.allow_training and f.trains_on_data is not False: reasons.append("data_policy_unverified_or_disallowed")
        if f.context_tokens is not None and context.input_tokens + context.options.max_output_tokens > f.context_tokens: reasons.append("context_limit")
        if f.max_output_tokens is not None and context.options.max_output_tokens > f.max_output_tokens: reasons.append("output_limit")
        cost = f.estimate(context.input_tokens, context.options.max_output_tokens)
        if context.options.max_estimated_cost_usd is not None and (cost is None or cost > context.options.max_estimated_cost_usd): reasons.append("estimated_budget_exceeded_or_unknown")
        if f.stale(): warnings.append("catalog_unverified_or_stale")
        if f.context_tokens is None: warnings.append("context_limit_unknown")
        if cost is None: warnings.append("cost_unknown")
        measurement = f.measurements.get(context.category)
        if measurement and measurement.mode != context.execution_mode:
            measurement = None
        quality = measurement.accuracy if measurement else (c.quality_tier - 1)/2
        if measurement is None: warnings.extend(["quality_uses_configured_tier", "speed_unknown"])
        row = {"capability_id": c.id, "name": c.name, "provider": c.provider_key, "model": c.model_id,
            "eligible": not reasons, "reasons": reasons, "warnings": warnings, "score": None,
            "estimated_cost_usd": cost, "cost_basis": "list_price_estimate" if cost is not None else "unknown",
            "cost_scope": f.cost_scope, "quality": quality, "quality_basis": "dev_measurement" if measurement else "configured_tier",
            "latency_ms": measurement.median_latency_ms if measurement else None, "components": {}}
        rows.append(row)
        if not reasons: eligible.append(row)
    costs = [r["estimated_cost_usd"] for r in eligible if r["estimated_cost_usd"] is not None]
    speeds = [r["latency_ms"] for r in eligible if r["latency_ms"] is not None]
    def utility(value, values, unknown):
        if value is None: return unknown
        lo, hi = min(values), max(values)
        return 1.0 if hi == lo else 1 - (value-lo)/(hi-lo)
    weights = WEIGHTS[context.preference.value]
    for row in eligible:
        utilities = (row["quality"], utility(row["estimated_cost_usd"], costs, 0), utility(row["latency_ms"], speeds, 0.5))
        row["components"] = dict(zip(("quality", "cost", "speed"), [v*w for v,w in zip(utilities, weights)]))
        row["score"] = sum(row["components"].values())
    def cost_key(row): return float("inf") if row["estimated_cost_usd"] is None else row["estimated_cost_usd"]
    ranked = sorted(eligible, key=lambda r: (-r["score"], cost_key(r), r["capability_id"]))
    if policy == "cheapest": ranked.sort(key=lambda r: (cost_key(r), r["capability_id"]))
    if policy.startswith("always:"): ranked = [r for r in eligible if r["capability_id"] == policy[7:]]
    if policy.startswith("random:"):
        ranked = sorted(eligible, key=lambda r: r["capability_id"])
        random.Random(digest([policy, context.goal])).shuffle(ranked)
    if policy == "legacy_rules":
        allowed = {r["capability_id"] for r in eligible}
        old = route_capabilities([c for c in registry.capabilities if c.id in allowed], context.preference, understand_task(context.goal))
        by_id = {r["capability_id"]: r for r in eligible}
        ranked = [by_id[i] for i in old.ranked_capability_ids]
        for item in old.candidates:
            by_id[item.capability_id]["score"] = item.score
            by_id[item.capability_id]["components"] = item.breakdown.model_dump() if item.breakdown else {}
    chosen = ranked[0] if ranked else None
    rest = ranked[1:]
    if chosen:
        rest.sort(key=lambda r: r["provider"] == chosen["provider"])
    summary = (f"Selected {chosen['name']} for {context.category} using {policy} and your {context.preference.value} preference. "
               f"Quality evidence: {chosen['quality_basis'].replace('_', ' ')}. Costs are estimates, not charges." if chosen else
               "No eligible capability. Review allowed services, output limits, data policy and budget; the exclusions below explain why.")
    return {"version": "policy-decision-v1", "policy_id": policy, "policy_version": "catalog-routing-v1",
        "registry_revision": registry.revision, "facts_revision": facts.revision, "context": context.model_dump(mode="json"),
        "weights": dict(zip(("quality", "cost", "speed"), weights)), "selected_capability_id": chosen["capability_id"] if chosen else None,
        "ranked_capability_ids": [r["capability_id"] for r in ranked],
        "fallbacks": [r["capability_id"] for r in rest[:context.options.max_attempts-1]],
        "candidates": sorted(rows, key=lambda r:r["capability_id"]), "explanation": summary}
