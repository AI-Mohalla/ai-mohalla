# Plan 03 — Measurable routing for the engineering major project

Status: active incremental refactor, started 21 November 2026. The legacy baseline, catalog-aware routing, saved routing settings and bounded fallback are implemented. The evaluation harness is in development. A held-out study and measured advantage remain open.

## Purpose and presentation

AI Mohalla remains an outcome-first platform. The engineering contribution is an explainable routing mechanism and an empirical study of when it helps: task accuracy versus estimated cost, latency and reliability. A good presentation should show the problem, alternatives, eligibility filters, score components, selection, actual execution, and held-out comparison results. A negative result is valid. Do not present configured tiers or mock responses as measured quality.

Users describe tasks and priorities. Provider/model restrictions are optional advanced controls; explicit model comparisons belong in existing Labs. This milestone narrows implementation scope without replacing the broader application context.

## Integration with the proposed refactor

This plan incorporates the refactor proposal into the existing stack. Keep provider delivery states, unknown usage, execution ownership and recovery. Reuse the existing adapters, registry, history and Labs. The original proposal is a local working draft.

| Proposal area | Repository implementation and action |
| --- | --- |
| Providers, P1 | Extend `providers/base.py`, `openai_compatible.py`, `anthropic.py`, `mock.py`, and `factory.py`; preserve async calls, delivery state, reported identity and unknown usage. Anthropic exists with offline tests; live validation is still pending. |
| Catalog, P2 | Extend `domain/registry.py` and `registry/catalog.py`; immutable digest-validated snapshots already exist. Add sourced facts and versioned measurement evidence without creating a competing registry. |
| Routing, P3 | Preserve `orchestration/select.py` as the `tier-routing-v1` baseline; evolve behind a policy boundary. Existing domain decisions already contain eligibility, ranks and weighted components. |
| Execution, P1/P3 | Extend shared `orchestration/execution.py` and `ExecutionRow`; preserve admission, owner isolation, cancellation and unknown outcomes. Migration `0012` adds child attempt records under the admitted execution. |
| Screens, P4 | Extend existing Tasks, History and worker-backed Labs. BYOK exists independently in Settings for Chat and workflows. Research reporting remains part of this plan. |
| Evaluation, P5/P6 | New offline harness using existing adapter/execution foundations. Start with extraction, numeric and classification graders. No model-generated code execution in the initial milestone. |
| Documentation | Contributor plans here; public behavior and API guidance in `apps/docs`. Update both when behavior changes. |

## Delivery sequence and acceptance

1. **Baseline and evidence (first slice).** Freeze 12 representative prompts across all four preferences. Persist the full routing decision, classifier output and exact policy-input catalog in the execution configuration before dispatch. Reproduce a decision after the live catalog changes. Preserve failure handling, owned reads and old records.
2. **Catalog and policy contracts.** Add sourced capabilities/context/prices, explicit unknowns and source dates. Separate measured usage from estimates. Define a pure policy input with frozen eligibility and calibration evidence. Preserve the old policy unchanged; introduce fixed-model baselines before the new policy.
3. **Small evaluation pilot.** Build task validation, deterministic graders, append-only records and report generation. Pilot extraction, math and classification on dev data with a small accessible model set. Select real models only after availability and budget are verified; live calls require explicit authorization.
4. **Catalog-aware policy.** Filter constraints, score task-specific quality/cost/latency, explain each exclusion and ranking. Define unknown handling, equal-value normalization, deterministic ties and empty-selection behavior. Use predicted task categories in normal and evaluated routing.
5. **Held-out study.** Freeze policies, catalog, dev-derived calibration, task splits and grader versions. Compare all individual models, cheapest, legacy, seeded random and catalog-aware policies. Publish paired differences with uncertainty and failure coverage.
6. **Bounded fallback and presentation.** Specify attempt/deadline/spending bounds and ambiguous-outcome behavior before introducing retry. Run separate live or explicitly simulated reliability experiments. Add presentation views to existing Labs and demonstrate saved explanations and honest replay labeling.

## Experimental rules

- Quality and speed calibration use dev data only; test results never update routing inputs during evaluation. Freeze evidence hashes as well as weights, prompts, model configurations and graders.
- The router sees its predicted category, not the dataset's answer/category label. Report classifier mistakes separately. Split related task templates together to reduce leakage.
- Define the permitted accuracy loss for cost comparisons and the permitted extra cost for quality comparisons before testing. Select any strongest-model baseline using dev data, and report every individual model.
- Reusing one recorded output per task/model supports an offline policy comparison. It does not establish live end-to-end latency or reliability. Report provider duration separately from routing/queue/retry duration; account for all attempted calls in fallback studies.
- Keep list-price estimates, actual billed amounts and local operating costs distinct. No API charge does not establish zero operating cost. Missing usage remains unknown; optional estimates live in separate fields.
- Public/synthetic tasks only. Replay for demos must be strict and labeled. Any future shared cache needs owner isolation and endpoint/configuration identity; a prompt hash alone is insufficient.

## First-slice limits

`routing-record-v1` is additive JSON inside existing execution configuration, requiring no schema migration. It includes `routing_decision`, `catalog_snapshot` and `task_understanding`. This preserves the exact catalog passed to the legacy policy, which may already have been filtered by provider configuration; it does not yet explain those pre-routing exclusions. Selection failures before execution admission have no routing record. Older records and explicit Labs comparisons may lack these fields. The runtime router and its tier-based conclusions remain unchanged.

## Current runtime and validation

Migration `0011` adds provider quota counters. Migration `0012` adds account routing settings and distinct execution attempt records. Catalog-aware executions save `routing-record-v2` with the routing context, catalog facts and attempted configurations. Fallback requires more than one allowed attempt and a definitive configuration or rate-limit failure. Unknown delivery ends the run. Verify the current checkout using the root README. Postgres concurrency, live providers and the held-out study remain outstanding.
