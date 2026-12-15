# Architecture

The Next.js web app and HTTP clients call FastAPI. The API owns validation, authorization, orchestration, persistence, credits, and provider dispatch. Provider-specific requests and response normalization live under `app/providers`. The Astro Starlight site publishes guides and a static OpenAPI snapshot.

## Code map

| Path | Responsibility |
| --- | --- |
| `apps/web/app/app` | Chat workspace, visual editor, templates, history, Labs, settings, and billing. |
| `apps/web/next.config.ts` | Same-origin rewrite from `/backend/:path*` to the API. |
| `apps/api/app/api` | Pydantic requests, response serialization, authorization, resource admission, and SSE endpoints. |
| `apps/api/app/orchestration` | Single-run and chat pipelines, classification, ranking, fallback, and execution recording. |
| `apps/api/app/domain`, `app/registry` | Policy inputs and records, task and model types, catalogs, and seeding. |
| `apps/api/app/providers` | Cloud, Ollama, and mock adapters, credential resolution, usage/error normalization, and quota counters. |
| `apps/api/app/workflows` | Graph validation, engine, expressions, supported tools and utilities, and templates. |
| `apps/api/app/billing` | Plan limits, credit reservations and settlement, ledger, and checkout gateway abstraction. |
| `apps/api/app/persistence`, `apps/api/alembic` | SQLAlchemy tables and sessions, and versioned schema changes. |
| `apps/api/app/worker.py` | Polling and recovery for Labs and interrupted single runs. |
| `apps/docs` | Public guides, OpenAPI generation, static build, link checks, and search. |

Paths beginning with `app/` in the API rows are relative to `apps/api`.

## Execution surfaces

| Surface | Entry and execution | Evidence |
| --- | --- | --- |
| Single run | `POST /v1/runs` classifies a goal and routes it through the server capability catalog. One active run per account, with optional request idempotency. | Run status, capability trace, routing input snapshot where available, and attempt/usage records. |
| Chat | `POST /v1/chat/sessions/{id}/messages` or `/messages/stream` uses a model registry that can include account models. The orchestrator plans one or more sequential steps and passes relevant context between them. | Persisted chat messages, route, per-step trace, fallback details, and credit usage. |
| Workflow | `POST /v1/workflows/{id}/execute` validates the saved graph and starts an execution of its current version. The engine tracks dependencies, branching, bounded loops, approvals, node retries, and cancellation. | Version snapshot, node execution rows, logs, approval state, and output. |
| Labs | `POST /v1/labs` persists explicit configurations and repetitions for the dedicated worker. Dispatch is sequential and uses the configured capability catalog. | Per-call status, configuration, usage, export, and append-only assessments. |

Chat streams terminal and progress events from a POST response. Workflow SSE reads saved execution snapshots through a GET endpoint and can close on pause or after its polling window. Workflow async execution uses in-process tasks. Labs uses persisted leases, heartbeats, and deadline recovery. On interruption, Labs retains uncertain in-flight outcomes and stops undispatched work.

## Routing and registry boundaries

Single runs use the capability registry, where each capability maps to a provider and a concrete model. `catalog_aware` is the default policy, `legacy_rules` provides the tier-based baseline, and `cheapest` provides a cost-first comparison policy. Ranking combines task fit with configured policy inputs, optional catalog facts, and account routing options. `routing-record-v1` retains the legacy input snapshot and decision. `routing-record-v2` adds facts and context for newer policies. Older records and failures before admission can lack this metadata.

The legacy policy uses weighted quality, cost, and latency tiers. Deterministic ties prefer an eligible default, then ID. Chat ranks eligible models from the model registry. Workflow AI Agent nodes use the configured registry model or the engine's default selection, subject to plan limits. The exact fallback behavior is specific to each execution surface. A one-shot run defaults to one attempt and can be configured for bounded fallback after definitive failures. Chat can try other eligible models during step execution. Workflows use their node settings. Labs uses explicit candidate configurations.

Adapters translate provider errors into normalized categories and delivery states. Preserve unknown usage and ambiguous delivery when recording results. Catalog metadata and human or rule-based Labs assessments serve different purposes in held-out evaluation. See [Plan 03](plans/03-measurable-routing.md) for the experimental protocol.

## Identity, storage, and credits

Email/password accounts use salted scrypt hashes. Opaque sessions store token hashes in the database, expire after seven days, and use HttpOnly, SameSite=Lax cookies with Secure in production. Resource endpoints filter by user and return 404 for another account's records. Protected writes check the browser origin and require JSON. Authentication throttling is per API process. The API adds `X-Request-ID` and uses `Cache-Control: no-store` for private execution surfaces.

Chat and workflow metering uses reservations, settlement, and ledger records. The billing service manages plan limits and period rollover. Checkout uses sandbox or Razorpay gateways. Signed Razorpay webhooks and payment verification update payment records. History reads owned records across multiple execution types and exposes inspection links.

The migration chain runs from `0001` through `0012`, with provider credentials in `0010`, quota counters in `0011`, and routing settings/attempt records in `0012`. See [runtime configuration](runtime.md) for provisioning, deployment, and secret handling.
