# Architecture

AI Mohalla currently implements a single-capability goal-to-answer loop. The [product context](../AI_Mohalla_Application_Context.md) defines the vision; the [root README](../README.md) covers setup and verification.

The [orchestration core plan](plans/01-orchestration-core.md) separates the target production pipelines and delivery gates from current behavior. Routing Step 1 and runtime/provider/snapshot Step 2A are implemented. Step 2B's richer capability constraints and measured metadata, durable admission, recovery, evaluation and production release gates remain planned.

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

1. An authenticated session is required. `POST /v1/runs` accepts `{goal, preference}`. Validation trims the goal, rejects empty input and limits it to 20,000 characters. Preference defaults to `balanced`.
2. Keyword heuristics classify the goal as summarize, code, explain or other, in that priority order.
3. The registry loads capabilities in ID order and copies them into a normalized immutable `catalog-v1` snapshot with a verified SHA-256 metadata revision. The pure routing policy excludes unavailable/task-incompatible entries, scores eligible candidates and returns a structured decision carrying that revision. The selected policy supplies the capability and explanation to the pipeline. The default catalog-aware policy can also apply account constraints and rank fallback candidates.
4. The provider factory validates runtime configuration and resolves an adapter. Explicit `PROVIDER_MODE=mock` selects mock execution; live mode requires credentials and rejects mock capabilities.
5. The shared execution service claims each dispatch before admitting it against provider quotas. It executes within the configured deadline and output limit and stores output, usage, identity and safe error metadata. Task output is not automatically judged.
6. The task projection is finalized and returned with its execution record. Optional owner-scoped idempotency keys reuse admitted tasks; a unique active-owner slot bounds tasks to one per account.

Selection and provider failures become saved failed runs with HTTP 200 and `status: failed`. Database failures during a run return a safe HTTP 503. Failures before selecting a capability have no trace. Unexpected exception details stay out of client responses. The narrow prototype uses request-owned synchronous database sessions; database work remains short and does not span provider awaits.

Other endpoints are `GET /health` (static liveness, not dependency readiness), `GET /v1/capabilities`, and the generated `/docs` and `/openapi.json`. Owned run list/detail endpoints support bounded cursor pagination and saved execution details.

The trace explains the selected capability, actual adapter, selection reason, execution latency, relative cost tier and fallback flag. Cost tiers are not billing measurements. Execution latency excludes routing and persistence when execution starts. Catalog-aware tasks can opt into bounded fallback after a definitive configuration or rate-limit failure. Labs executes its explicit configurations.

## Routing and registry

The default `catalog_aware` policy uses catalog facts, account restrictions and any supplied development measurements. Unknown facts are recorded explicitly. The owned `/v1/routing` endpoints expose settings, catalog and preview. Migration `0005` adds account settings, child attempts and quota counters. See [Plan 03](plans/03-measurable-routing.md) for the study design.

The legacy baseline follows below.

`route_capabilities()` returns a `RoutingDecision` containing policy version, task type/preference, selected ID, ranked IDs and every candidate's eligibility/rejection codes and weighted score components. Policy `tier-routing-v1` is deterministic and performs no I/O. Duplicate capability IDs are rejected.

Eligible candidates receive normalized utilities: quality `(quality_tier − 1) / 2`, cost `(3 − cost_tier) / 2`, latency `(3 − latency_tier) / 2`. The final score is the weighted sum divided by total weight. Scores are in [0, 1]; they represent configured metadata utility, not confidence or measured cost.

| Preference | Quality | Cost | Latency |
| --- | --- | --- | --- |
| quality | 3 | 0.5 | 0.5 |
| speed | 0.5 | 0.5 | 3 |
| cost | 0.5 | 3 | 0.5 |
| balanced | 1 | 1 | 1 |

Task support requires an exact normalized task match or the existing `other` general-purpose declaration. An unsupported specialist is excluded rather than receiving a score penalty. An empty eligible set fails explicitly. Ties prefer an eligible default, then capability ID; a default never bypasses eligibility. Both seeded capabilities support every current task: quality still picks Mohalla Strong; speed, cost and balanced still pick Mohalla Fast.

New admitted task executions persist the full decision, task understanding and exact policy-input catalog under `routing-record-v1` in execution configuration before dispatch. The run table also retains the public explanation. Snapshots are configured metadata, not measured evidence. Pre-routing provider exclusions are not included; older records and failures before execution admission lack this record. This is per-execution evidence, not a central catalog-history service. Catalog-aware execution records use `routing-record-v2` to include policy context and facts alongside the registry snapshot. Provider configuration is validated at resolution and for available entries during production startup.

Default seeding populates an entirely empty capability table. The explicit --add-anthropic option can also add a configured capability to an existing catalog. Changes to seed definitions or model environment variables do not update existing rows. To add a capability, register its metadata and an existing provider key. To add a provider, implement the protocol and register it in the factory. Preserve the public goal/preference contract where possible.

## Configuration and persistence

Backend settings resolve `apps/api/.env`, then root `.env`, independent of working directory. Root values override the app file; exported environment variables override both. Relative SQLite paths still depend on the working directory, so follow the README's commands from `apps/api`.

`DATABASE_URL` defaults to local SQLite and also supports Postgres. URL normalization selects psycopg for plain Postgres aliases and adds SSL for Supabase database hosts when no mode is supplied. Alembic uses the same URL, escaping percent signs for ConfigParser. Tests always use in-memory SQLite and blank provider credentials.

Apply migrations before the first startup of a fresh database. Startup `create_all()` and automatic seeding run only in development and do not record migration history. Production requires explicitly migrated/provisioned tables and an available, valid catalog. `python -m app.registry.seed` is an explicit operator command for empty catalogs. Review existing schemas before adopting migration tracking; do not blindly apply the initial migration over existing untracked tables.

`APP_ENV` is `development` (default) or `production`; `PROVIDER_MODE` is `mock` (default) or `live`. A key alone never enables paid calls. Production rejects mock mode, SQLite, missing live credentials and non-HTTPS or credential-bearing provider URLs. Model settings are `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `MOHALLA_FAST_MODEL` and `MOHALLA_STRONG_MODEL`. The adapter calls `/chat/completions` with `PROVIDER_TIMEOUT_SECONDS` (default 60; bounded at 120) and no retry. The web proxy uses `API_URL`, defaulting to `http://127.0.0.1:8000`; Next.js does not automatically load the repository root `.env`.

## Provider and snapshot contracts

`CompletionResult` internally carries text, optional input/output/total token usage, provider request ID, reported model, finish reason and a mock flag. Missing/malformed counts stay unknown, and inconsistent totals are discarded rather than invented. Mock usage is explicitly zero. No monetary cost is inferred from token counts.

`ProviderError` carries a safe message, category, optional HTTP status/Retry-After and delivery state (`not_dispatched`, `response_received`, `unknown`). Categories distinguish configuration, invalid request, authentication, rate limit, unavailability, timeout, network and invalid response. None grants retry permission; read timeouts and network failures conservatively retain unknown delivery. Only the safe message is currently exposed by the API. Execution records persist these metadata; unknown outcomes are never automatically replayed.

Snapshot types contain catalog fields, not settings or provider credentials. IDs/tasks are normalized into stable order, nested task collections are immutable, metadata changes produce new revisions and deserialization validates the digest. Evidence is explicitly `configured_tiers`; observed measurements, freshness and historical version storage are not implemented yet.

## UI conventions

Keep the supplied logo proportions and cream/olive palette. Shared typography variables live in `globals.css`: body copy is 16–18px, controls/supporting text 14px and compact labels 12px. Maintain contrast, visible keyboard focus, responsive layouts and sufficiently large controls when adding features. The UI must label mock responses and keep run details available without asking users to select models.

## Identity and session boundary

`app/api/auth.py` owns signup/login/me/logout under `/v1/auth`. Passwords use scrypt (N=16384, r=8, p=5) with independent random salts. Sessions use random 256-bit tokens in HttpOnly, SameSite=Lax cookies; only SHA-256 token digests are persisted, with seven-day absolute expiry. Production cookies require HTTPS. Reauthentication rotates the browser's current session; logout deletes it. Expired rows are removed when a session is created.

Browser writes require JSON and a configured trusted Origin; cross-site Fetch Metadata is rejected. A bounded per-worker IP limiter protects signup/login, with shared ingress limiting still needed for multi-worker deployment. Validation responses omit submitted values to prevent password reflection. These choices follow the [OWASP authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

`users` and `auth_sessions` store identity/session state; nullable `runs.user_id` preserves pre-auth records while associating every new HTTP-submitted run with its authenticated owner. Owned history excludes unowned legacy records and returns 404 for another account’s IDs. The web `/login` and `/signup` pages use the same-origin backend proxy; session cookies, never browser storage, hold authentication. Browser sessionStorage temporarily preserves a goal draft across sign-in. Provider credentials remain unrelated to client identity.


## Integrated prototype execution and Labs

The Next.js `/app` shell separates Tasks/History from Experiment Labs. The HTTP task contract still accepts goal/preference and returns synchronously. `GET /v1/runs` and `GET /v1/runs/{id}` are owner-scoped; list cursors use creation time plus ID, default 20/max 100. Optional `Idempotency-Key` values are unique per user and retained with the run. Reuse with different content returns 409; an admitted running task returns its ID in the conflict detail. All task/Labs responses use `Cache-Control: no-store`.

`executions` is the shared one-attempt record for Tasks and Labs. Each row references a task or experiment, owns a frozen capability/prompt/settings snapshot, and transitions `pending → dispatching → succeeded | failed | outcome_unknown`; undispatched Labs rows may become `cancelled`. Results are finalized conditionally so recovery can fence late returns. Execution usage and safe provider metadata are JSON fields. Requested and reported model identities are separate. New routed task executions also contain ranked decisions and their catalog snapshots; explicit Labs comparisons do not route and lack these fields.

`experiments` stores the requested comparison, schedule ownership, deadline, cancellation flag and worker lease. States are queued, running, succeeded, partial, failed, cancelled, or interrupted. A nullable unique active-owner field enforces one active comparison per account. The worker claims via conditional database updates, renews its lease, executes candidates sequentially using the shared service, and preserves successes when another candidate fails. A lease loss cannot authorize replay. Stale leases are recovered by the worker; an offline worker cannot itself publish a failure, so clients show queued/running saved state rather than inventing progress. Cancellation stops future dispatch but does not undo an active remote call.

`request_keys` protects task admission; `assessments` records append-only human opinions and versioned property checks. Comparison creation is bounded by the active-owner constraint, not an exactly-once API guarantee after completion: after an ambiguous submission response, inspect saved comparisons before starting another. No queue jobs are spawned inside request handlers.

The shared service uses synchronous SQLAlchemy sessions owned by the invoking request/worker unit, commits before network awaits, and does not share sessions with heartbeat work. This narrow local implementation is not a scalable async database/worker design. One worker is the supported prototype topology; real Postgres contention and multi-process operation require release testing.

Migration 0003 adds these tables and the task active-owner constraint without rewriting prior run data. Legacy details return null execution metadata. After 180 seconds, task recovery reconciles a stored successful execution into the task projection or marks unresolved work interrupted; it never calls a provider. Provider/runtime changes cannot silently substitute mock/live execution for an admitted Labs snapshot.
