# Architecture

AI Mohalla currently implements a single-capability goal-to-answer loop. The [product context](../AI_Mohalla_Application_Context.md) defines the vision; the [root README](../README.md) covers setup and verification.

The [orchestration core plan](plans/01-orchestration-core.md) separates the target production pipelines and delivery gates from current behavior. Its first routing-foundation step is implemented; durable admission, recovery, evaluation and production release gates are still planned.

## Code map

| Location | Responsibility |
| --- | --- |
| `apps/api/app/api/` | HTTP contracts, validation and status codes |
| `apps/api/app/domain/` | Domain types and immutable internal routing decisions; no network, database or framework dependencies |
| `apps/api/app/orchestration/` | Understand the task, select, execute, evaluate and persist |
| `apps/api/app/registry/` | Capability metadata, seeding and lookup; no model calls |
| `apps/api/app/providers/` | Provider protocol, mock and OpenAI-compatible adapter |
| `apps/api/app/persistence/` | SQLAlchemy models, engines and sessions |
| `apps/api/app/observability/` | Request ID middleware |
| `apps/api/alembic/` | Database migrations |
| `apps/api/tests/` | Isolated backend and migration tests |
| `apps/web/app/` | Next.js UI and shared styles |
| `apps/web/public/brand/` | Logo assets and usage guidance |
| `apps/docs/` | Independent Astro Starlight product documentation site, generated API reference and contract/link checks |
| `infra/docker-compose.yml` | Optional local Postgres |

The web app owns presentation and calls the API through the `/backend/*` rewrite in `apps/web/next.config.ts`. Capability routing belongs in backend orchestration. Provider-specific HTTP details stay in adapters. Clients and API share the HTTP/OpenAPI contract rather than a runtime package.

## Goal execution

1. `POST /v1/runs` accepts `{goal, preference}`. Validation trims the goal, rejects empty input and limits it to 20,000 characters. Preference defaults to `balanced`.
2. Keyword heuristics classify the goal as summarize, code, explain or other, in that priority order.
3. The registry loads capabilities in ID order. The pure routing policy excludes unavailable/task-incompatible entries, scores eligible candidates and returns a structured decision. The compatibility wrapper supplies the chosen capability and explanation to the current pipeline.
4. The provider factory resolves an adapter. A blank `OPENAI_API_KEY` selects the mock for OpenAI-compatible capabilities.
5. The adapter executes once. The evaluation step currently accepts its result unchanged.
6. The run and trace are persisted, then returned as `{run_id, status, output, error, trace}`.

Selection and provider failures become saved failed runs with HTTP 200 and `status: failed`. Database failures during a run return a safe HTTP 503. Failures before selecting a capability have no trace. Unexpected exception details stay out of client responses. Synchronous registry reads and run writes run in worker threads.

Other endpoints are `GET /health` (static liveness, not dependency readiness), `GET /v1/capabilities`, and the generated `/docs` and `/openapi.json`. There is no run-history endpoint.

The trace explains the selected capability, actual adapter, selection reason, execution latency, relative cost tier and fallback flag. Cost tiers are not billing measurements. Execution latency excludes routing and persistence when execution starts. No fallback currently runs.

## Routing and registry

`route_capabilities()` returns a `RoutingDecision` containing policy version, task type/preference, selected ID, ranked IDs and every candidate's eligibility/rejection codes and weighted score components. Policy `tier-routing-v1` is deterministic and performs no I/O. Duplicate capability IDs are rejected.

Eligible candidates receive normalized utilities: quality `(quality_tier − 1) / 2`, cost `(3 − cost_tier) / 2`, latency `(3 − latency_tier) / 2`. The final score is the weighted sum divided by total weight. Scores are in [0, 1]; they represent configured metadata utility, not confidence or measured cost.

| Preference | Quality | Cost | Latency |
| --- | --- | --- | --- |
| quality | 3 | 0.5 | 0.5 |
| speed | 0.5 | 0.5 | 3 |
| cost | 0.5 | 3 | 0.5 |
| balanced | 1 | 1 | 1 |

Task support requires an exact normalized task match or the existing `other` general-purpose declaration. An unsupported specialist is excluded rather than receiving a score penalty. An empty eligible set fails explicitly. Ties prefer an eligible default, then capability ID; a default never bypasses eligibility. Both seeded capabilities support every current task: quality still picks Mohalla Strong; speed, cost and balanced still pick Mohalla Fast.

The full decision currently remains internal/in-memory; the existing run table persists its public explanation, including version and score. Catalog snapshots and durable decision/attempt records are a later planned slice. Runtime provider configuration, context limits, budget and deadline checks are not yet part of eligibility.

Seeding only populates an entirely empty capability table. Changes to seed definitions or model environment variables do not update existing rows. To add a capability, register its metadata and an existing provider key. To add a provider, implement the protocol and register it in the factory. Preserve the public goal/preference contract where possible.

## Configuration and persistence

Backend settings resolve `apps/api/.env`, then root `.env`, independent of working directory. Root values override the app file; exported environment variables override both. Relative SQLite paths still depend on the working directory, so follow the README's commands from `apps/api`.

`DATABASE_URL` defaults to local SQLite and also supports Postgres. URL normalization selects psycopg for plain Postgres aliases and adds SSL for Supabase database hosts when no mode is supplied. Alembic uses the same URL, escaping percent signs for ConfigParser. Tests always use in-memory SQLite and blank provider credentials.

Apply migrations before the first startup of a fresh database. Startup `create_all()` is a development convenience and does not record migration history. Review existing schemas before adopting migration tracking; do not blindly apply the initial migration over existing untracked tables.

Model settings are `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `MOHALLA_FAST_MODEL` and `MOHALLA_STRONG_MODEL`. The adapter calls `/chat/completions` with a 60-second timeout and no retry. The web proxy uses `API_URL`, defaulting to `http://127.0.0.1:8000`; Next.js does not automatically load the repository root `.env`.

## UI conventions

Keep the supplied logo proportions and cream/olive palette. Shared typography variables live in `globals.css`: body copy is 16–18px, controls/supporting text 14px and compact labels 12px. Maintain contrast, visible keyboard focus, responsive layouts and sufficiently large controls when adding features. The UI must label mock responses and keep run details available without asking users to select models.
