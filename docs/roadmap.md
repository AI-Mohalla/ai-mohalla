# Scope and roadmap

## Implemented

A user submits a goal and a quality/speed/cost/balanced preference. Heuristic routing selects one capability from the registry, executes through a mock or OpenAI-compatible adapter, and saves the result with an explanatory trace. The web UI provides starter prompts, readable results and run details. Evaluation is a pass-through stub.

An independent product documentation site in `apps/docs` covers regular users and API developers, with search, guides and a generated API reference. Contributor guides stay in `docs/`. The documentation site is not yet hosted.

The first routing-foundation step now filters task-incompatible/unavailable candidates and produces a versioned, deterministic decision with per-candidate scores and rejection reasons. The existing HTTP contract is preserved; full routing decisions are not persisted yet.

## Active backend sequence

Follow [Plan 01 — Orchestration core](plans/01-orchestration-core.md): routing foundation (implemented) → registry/provider contracts → durable admission and tenancy → bounded execution with a second provider → evaluation evidence → production release gates → permissioned workflows/tools. Each step has its own acceptance criteria; implementing one does not imply the later guarantees exist.

## Future work

These are planning areas, not implemented features or release commitments.

| Area | Intended outcome |
| --- | --- |
| Identity and access | Users, ownership of runs and API authentication |
| Additional providers and fallback | A second provider and explicit recovery behavior |
| Evaluation experiments | Compare recorded outcomes across quality, cost and latency |
| Tools, agents and workflows | Coordinate multiple steps or capabilities |
| Developer platform | API keys and broader capability access |
| Production readiness | Rate limits, usage/billing, CI, monitoring and deployment |
| Documentation publishing | Host the static docs site and keep public guides/API references current with each product change; see the [documentation policy](README.md#product-documentation-website) |

Keep future work aligned with the [product context](../AI_Mohalla_Application_Context.md): users ask for outcomes, not models. Choose the next slice explicitly before expanding scope.
