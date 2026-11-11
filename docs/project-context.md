# Project context for future work

Last inspected: 2026-11-11. This is a code-based snapshot; recheck relevant files before changing behavior.

## Product and current scope

AI Mohalla is an adaptive AI orchestration platform. Its north star is **users ask for outcomes, not models**. It serves general users and, eventually, developers building against heterogeneous AI capabilities. The research question is how to select and coordinate capabilities across quality, cost, latency, reliability, and task requirements.

Product authority: `AI_Mohalla_Application_Context.md`. Engineering boundaries: `docs/architecture/modules.md`. Current implementation slice: `docs/plans/00-skeleton.md`. Future scope: `docs/roadmap.md`.

The implemented slice is a small synchronous-response user-goal loop with one selected capability per request. Task understanding and routing are deterministic heuristics. Evaluation accepts every result. Agents, tools, decomposition, adaptive learning, real fallback, auth, billing, streaming, and history retrieval are not implemented.

## Repository map

| Location | Responsibility |
| --- | --- |
| `apps/api/app/main.py` | FastAPI app, startup table creation and registry seeding, CORS, request IDs |
| `apps/api/app/api/` | HTTP schemas and routes |
| `apps/api/app/domain/models.py` | Pydantic domain types and enums |
| `apps/api/app/orchestration/` | Understand → select → execute → evaluate → persist |
| `apps/api/app/registry/catalog.py` | Capability seed, database loading and conversion |
| `apps/api/app/providers/` | Provider protocol, mock, OpenAI-compatible HTTP adapter, factory |
| `apps/api/app/persistence/` | Synchronous SQLAlchemy engine, sessions, capability/run tables |
| `apps/api/alembic/` | Initial schema migration and environment configuration |
| `apps/api/tests/` | Task classification, selection, API and configuration tests |
| `apps/web/app/page.tsx` | Client form, preference controls, result and trace rendering |
| `apps/web/app/globals.css` | Plain CSS styling |
| `apps/web/next.config.ts` | `/backend/*` proxy to API |
| `infra/docker-compose.yml` | Optional Postgres 16 database |

Stack: Python >=3.12, FastAPI, Pydantic v2/settings, SQLAlchemy 2, Alembic, psycopg, httpx, uv; Next.js 15, React 19, TypeScript, pnpm. There is no shared runtime package; the API contract connects the apps.

## Request flow and contracts

1. Browser submits `POST /backend/v1/runs` with `{goal, preference}`. Next rewrites this to the API's `/v1/runs`.
2. `RunCreate` strips whitespace before validating goal length 1–20,000 and preference (`balanced`, `quality`, `speed`, `cost`; default `balanced`). Empty/whitespace-only goals are rejected.
3. `understand_task()` classifies by substring keywords in this priority: summarize, code, explain, otherwise other.
4. Registry loads all stored capabilities. Selection ignores unavailable entries and scores each remaining entry.
5. Provider factory resolves the selected provider. A blank `OPENAI_API_KEY` substitutes the mock for an OpenAI-compatible capability.
6. Adapter completes once; evaluation passes through unchanged. Selection/provider failures become a saved failed run. Unexpected exception text is kept out of client responses; known provider errors use safe messages. Database failures return HTTP 503.
7. Orchestrator persists the run and flattened trace, then returns `{run_id, status, output, error, trace}`. A provider failure still returns HTTP 200 with `status: failed`.
8. UI renders output and selection details. It does not decide which model runs.

Other routes: `GET /health` returns a static status (no database/provider readiness check); `GET /v1/capabilities` lists catalog metadata without provider/model identifiers. There is no run retrieval endpoint.

Trace fields: capability ID/name, selection reason, actual adapter key, execution latency in milliseconds, cost tier, and `fallback_used` (always false currently). Latency excludes task understanding, selection and database persistence when execution starts. Failures before capability selection have no trace. Cost is a metadata tier, not measured usage or billing.

## Routing details

Score = task fit × `(quality weight × quality tier + cost weight × (4 − cost tier) + latency weight × (4 − latency tier))`.

| Preference | Quality weight | Cost weight | Latency weight |
| --- | --- | --- | --- |
| quality | 3 | 0.5 | 0.5 |
| speed | 0.5 | 0.5 | 3 |
| cost | 0.5 | 3 | 0.5 |
| balanced | 1 | 1 | 1 |

Task fit is 1 when the task matches or the capability supports `other`, otherwise 0.3. Thus `other` currently acts as a wildcard, not merely a distinct task category. Both seeds support every current task, so their routing depends only on preferences.

Seeds: `general-fast` / Mohalla Fast has quality/cost/latency tiers 1/1/1 and is default; `general-strong` / Mohalla Strong has 3/3/3. Quality chooses Strong; cost, speed and balanced choose Fast. Ties preserve input order; registry reads order by capability ID for deterministic results. The default fallback branch requires a nonpositive score, which valid current tiers and weights cannot produce.

Seeding happens only if the entire capability table is empty. Changing model environment variables or seed definitions does not update existing rows, and missing seed rows are not restored in a partially populated table.

## Configuration and local development

Never copy secrets from `.env` into documentation or tool output. A later sanitized connection check on 2026-11-11 reached the configured Supabase pooler but received `(ENOTFOUND) tenant/user ... not found`. The hosted connection remains unresolved: replace `DATABASE_URL` using the project's Connect → Session pooler URI, preserving its exact host and project-qualified username. The README documents this and the explicit SQLite override for local development; no secrets were changed.

Backend settings resolve `apps/api/.env` and the root `.env` from the source file location, independent of working directory; root values override the app file and exported environment variables override both. Documented commands run from `apps/api`. `DATABASE_URL` defaults to local SQLite; Supabase Postgres is supported for a hosted database. Configuration parses URLs, converts `postgres://` and `postgresql://` to the psycopg driver, and adds `sslmode=require` for actual `.supabase.com`/`.supabase.co` database hosts when no SSL mode was provided. SQLite URLs are preserved. Memory tests share connections via StaticPool. Alembic uses the same normalized URL with percent signs escaped for ConfigParser.

Provider settings: `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `MOHALLA_FAST_MODEL` (default `gpt-4o-mini`), `MOHALLA_STRONG_MODEL` (default `gpt-4o`). These are repository defaults, not recommendations about current models. Adapter uses `/chat/completions`, temperature 0.3, and a 60-second HTTP timeout. It translates timeout, HTTP status, and network exceptions; it does not retry.

Web proxy uses `API_URL`, default `http://127.0.0.1:8000`. Backend CORS defaults to localhost/127.0.0.1 port 3000. CLI arguments determine the Uvicorn bind address. Root `.env` loading is explicitly configured for Python, not for Next.js.

Run backend from `apps/api`: `uv sync --group dev`, `uv run alembic upgrade head`, then `uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`. Run web from `apps/web`: `pnpm install`, `pnpm dev`. For offline backend work, explicitly set `DATABASE_URL=sqlite+pysqlite:///./mohalla.db` and leave the API key blank.

## Verified baseline

On 2026-11-11, using installed dependencies:

- Backend: `DATABASE_URL=sqlite+pysqlite:///:memory: OPENAI_API_KEY= .venv/bin/python -m pytest -q` from `apps/api`: **11 passed**. One dependency deprecation warning concerned Starlette TestClient's use of httpx. Installed virtual environment uses Python 3.14.
- Web: `./node_modules/.bin/tsc --noEmit --incremental false` from `apps/web`: **passed**.
- No live provider call, hosted database connection, browser interaction, production build, or migration execution was verified in this analysis.

The pre-push review expanded the backend suite to 48 passing tests, including error paths and migration upgrade/check/downgrade/upgrade. Tests now force an in-memory database and blank API key before importing application modules, and clean up overrides/engines after each client. Production build passed with Next.js 15.5.29 and PostCSS 8.5.32; frontend and backend production dependency audits reported no known vulnerabilities after updates, including certifi 2026.10.23. See `docs/pre-push-review.md` for final verification and limitations.

## Observed gaps to consider when relevant

- The orchestration pipeline offloads synchronous registry reads and run writes to worker threads. Selection/provider failures are persisted when the database remains available; database failures are returned as a safe 503.
- Startup `create_all()` coexists with Alembic. Existing tables created at startup are not automatically recorded as migrated; select a migration strategy before evolving schemas.
- The redesigned UI distinguishes validation and connection errors, clears stale results on submission, and labels mock responses. See `docs/ui-design.md` for its visual and interaction direction.
- Frontend interaction checks are manual; there is no automated browser suite or CI workflow yet.

These are observations for future scope decisions, not changes made during this analysis.

## Guidance for subsequent changes

Keep routing in orchestration, provider HTTP details in adapters, and persistence policy out of domain types. Add capabilities through registry metadata and adapters while preserving the goal/preference API and UI contract where possible. Treat evaluation, fallbacks, auth and workflows as deliberate new slices rather than existing features.

The working tree already contained modified tracked files and untracked tests/docs when this analysis began. Preserve those changes; do not assume they are disposable or committed. The initial analysis added documentation; the subsequent UI refinement updated the frontend and added `docs/ui-design.md`.
