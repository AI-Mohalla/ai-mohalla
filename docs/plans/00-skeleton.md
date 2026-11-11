# Plan 00 — Skeleton (user-goal loop)

## Status

Skeleton code is in `apps/api` and `apps/web`. See the root README to run it.

## Goal

Prove the product north star with the smallest working loop:

A user submits a **goal** and a **preference**. The platform **selects a capability** from a registry, **executes** it, and returns an answer plus **useful transparency**.

Users ask for outcomes, not models. Routing must not live in the UI.

## Success for this slice

- User can type a goal, pick Quality / Speed / Cost / Balanced, and get one answer.
- Capability is chosen from a **registry**, not hardcoded in the web app.
- Response includes a **trace** (what ran, why, latency, cost tier).
- A new capability or provider can be added without changing the HTTP or UI contract.

## Non-goals

- Auth and user accounts
- Multi-step workflows, agents, or tools
- Real evaluation, fallbacks, or multi-provider failover
- Developer marketplace / API keys
- Production hardening (rate limits, billing, CI, deploy)

## Stack (locked)

- API: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, `uv`
- Web: Next.js App Router, TypeScript
- DB: Supabase Postgres (SQLAlchemy + Alembic). Tests use in-memory SQLite. `infra/docker-compose.yml` is an optional local Postgres fallback.
- First real provider: OpenAI-compatible chat completions (`OPENAI_API_KEY`, `MOHALLA_FAST_MODEL`, `MOHALLA_STRONG_MODEL`)
- One mock provider for tests

## Orchestration in this slice

Single-capability routing only:

1. **Understand** — heuristic task type (not a second LLM).
2. **Select** — score registry entries by task fit and preference weights.
3. **Execute** — provider adapter, with timeout and clean errors.
4. **Evaluate** — no-op stub that accepts the result (interface for later research).
5. **Deliver** — output + trace.

Seed **two** capabilities (same adapter family, different cost/quality/latency metadata) so preference actually changes routing.

## HTTP (minimal)

- `GET /health`
- `GET /v1/capabilities`
- `POST /v1/runs` — `{ goal, preference }` → `{ run_id, output, trace }`

No auth. Persist runs so history and evaluation can attach later.

## Verification

- Unit tests with mock provider: cost-first vs quality-first pick different seeded capabilities.
- Manual: submit a goal in the UI; transparency panel shows selection.
- Error path: API down surfaces a clear message.
