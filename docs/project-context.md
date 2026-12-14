# Developer context and onboarding

This guide preserves the context needed to continue development or join the project. Keep it current with architectural and scope changes; use [architecture.md](architecture.md) for implementation details and the [root README](../README.md) for executable setup instructions.

## Product intent

AI Mohalla is an adaptive orchestration platform: **users ask for outcomes, not models**. A goal and its priorities should determine the capability used. The long-term ecosystem includes models, agents and tools, serving both people using the UI and developers consuming the platform API. The [application context](../AI_Mohalla_Application_Context.md) is the full product source of truth.

The research direction is how to select and coordinate heterogeneous capabilities across task fit, quality, cost, latency and reliability. The current heuristic router is a baseline for that research, not a learned policy or evidence that the platform achieves an optimal trade-off.

## What exists today

The application is a development skeleton with one selected capability per request, a persistent run and an explanatory trace. The Next.js client submits goals to a FastAPI service. Its compact workspace has direct empty-draft entry, client-side task navigation, an auto-growing composer, recent tasks and saved answers. Inline refinement creates a new run with explicit prior-answer context; a shell-scoped result cache avoids redundant fetches after submission. Python >=3.12, Pydantic, SQLAlchemy, Alembic and uv form the backend; the frontend uses Next.js 15, React 19, TypeScript and pnpm. Lockfiles record concrete dependency versions.

Task classification is keyword-based. Routing scores registry metadata, the provider executes once, and evaluation accepts the output unchanged. Explicit `PROVIDER_MODE=mock` (the default) selects demo output even if a key exists. `live` requires configured credentials and never falls back to mock.

The first [orchestration core slice](plans/01-orchestration-core.md) adds a pure versioned routing decision: availability/task eligibility, normalized weighted score components, ranked IDs and deterministic ties. New admitted task executions persist the full decision, classifier output and policy-input catalog in their configuration. Failures before execution admission still have no full record. This foundation does not make the service production-ready or establish an optimal routing policy.

Step 2A adds immutable digest-validated catalog snapshots and typed internal provider usage/error metadata. Production configuration fails closed on mock/missing credentials, requires Postgres/HTTPS and a valid catalog, and performs no automatic schema creation/seeding. The full Step 2 is not complete: modality/context/config filtering before ranking, pricing freshness, measured evidence and historical storage remain Step 2B or later.

The two seeded catalog entries, Mohalla Fast and Mohalla Strong, have different metadata and configurable models. With the legacy policy, quality selects Strong and the other preferences select Fast. Catalog-aware routing uses its own weights and available evidence. These are static tiers, not benchmarked quality, measured price or service-level guarantees.

Owned history, shared execution records, a mocked-contract-tested Anthropic adapter, and saved worker-backed Labs comparisons are implemented for the local prototype. Live provider validation and Postgres concurrency verification remain outstanding. Catalog-aware tasks support bounded fallback after definitive failures. Measured routing quality, tools, agents, multi-step workflows, billing and production deployment remain future work. The [roadmap](roadmap.md) tracks these areas; the [initial slice plan](plans/00-skeleton.md) preserves the original scope and acceptance criteria.

Email/password signup, login, revocable seven-day cookie sessions and ownership of new runs are implemented. See the root README for migration and hosting requirements. Email verification/recovery and developer API keys remain planned.

## Reading and first-run path

**Current development priority:** [Plan 03 — Measurable routing](plans/03-measurable-routing.md) extends the prototype for the engineering major project: preserve the baseline, record reproducible evidence, then evaluate catalog-aware routing on held-out tasks. Plan 02 remains the implemented workspace foundation.

**Previous milestone:** [Plan 02 — Integrated platform prototype v0.1](plans/02-integrated-platform-v0.1.md) completes shared execution records, task history, a second provider and Experiment Labs using the same backend. Experimentation is a major feature alongside normal task execution; controlled orchestration research follows the working prototype. The long-term audiences include AI systems researchers, but differentiation remains unproven. Plan 01 retains production release requirements. See Plan 03 for the current refactor scope.

1. Read the product context, then this guide to distinguish the vision from implemented behavior.
2. Follow the root README from a fresh database. Apply migrations before starting the API. Use `APP_ENV=development`, `PROVIDER_MODE=mock` and SQLite first so onboarding does not depend on hosted credentials.
3. Submit the same goal with Cost and Quality and inspect the selected capability and trace. Mock mode should choose different catalog entries without making model calls.
4. Read the architecture guide and trace `page.tsx` → API router/schema → orchestration pipeline → registry/provider → persistence. The code map there gives exact locations.
5. Run the backend suite and frontend build using the README commands before modifying behavior. Backend tests force in-memory SQLite and mock credentials.
6. Use the [glossary](glossary.md) for consistent terminology. For UI work, read the [design conventions](ui-design.md).

## Decisions and why they matter

| Decision | Reason and when to revisit |
| --- | --- |
| Routing lives in backend orchestration | Every client should receive the same selection policy. Change the policy behind the goal/preference contract rather than asking each UI to pick models. |
| Capabilities are registry entries; providers are adapters | New integrations should extend metadata and a narrow protocol. Revisit adapter contracts when adding tools, agents or non-text inputs. |
| Heuristic understanding and versioned tier scoring after eligibility | Establish a transparent, inexpensive baseline. Unsupported or unavailable candidates must not win by score or default status. Replace the baseline based on recorded evaluations, not assumed superiority. |
| Persist successful and failed runs | Evaluation and reliability work need recorded outcomes. Add user ownership and retention rules before exposing history publicly. |
| SQLite for quick local work; Postgres supported | Contributors can run offline, while shared environments can use Postgres. SQLite migration tests do not replace live Postgres verification. |
| One execution step; pass-through evaluation | Keep the initial slice bounded. Fallback, retries and multi-step workflows require explicit design and tests. |
| OpenAPI is the API contract | Public developer documentation should reflect the running schema rather than a second manually maintained definition. |

When a decision changes, update its rationale and affected guides in the same PR. Preserve significant decisions and implementation plans for future reference; remove disposable review output and repeated explanations. The active [orchestration plan](plans/01-orchestration-core.md) defines proposed durable admission, recovery, spending, evaluation and production release gates; Steps 1 and 2A are implemented, not the remaining production guarantees.

## Development cautions

- Startup table creation does not record an Alembic revision. Review an existing database before adopting migration tracking; never blindly apply the initial migration over its tables.
- Seeding only fills an entirely empty capability table. Updating model environment variables does not modify existing capability rows.
- A failed execution normally returns HTTP 200 with `status: failed`; database failures during a run return 503. Clients must handle both transport status and run status.
- `/health` reports application liveness, not database or model-provider readiness. Owned run list/detail endpoints and workspace history expose saved results; unowned legacy rows remain private.
- A Supabase `tenant/user not found` error requires checking the exact host and project-qualified username from its Connect dialog. Follow the root README; keep credentials out of docs and commits.
- The root `.env` is explicitly loaded by Python. Configure Next.js proxy settings in its environment as described in the architecture guide.
- Provider keys remain on the backend. Development tests and public docs must not embed real credentials or require paid calls by default.
- Automated coverage is concentrated on the backend and migrations. A frontend build checks compilation/types; browser behavior still needs manual verification. CI and production hardening remain future work.

Contributor documentation lives here. Public documentation for regular users and platform API consumers is implemented in `apps/docs` as an independent Astro Starlight site with audience-specific navigation. Markdown/MDX guides are editable separately from a generated OpenAPI reference; `pnpm api:check` detects contract drift. See the [documentation policy](README.md) and [docs app maintenance guide](../apps/docs/README.md). The site can run locally without the product API; hosting is not configured.
