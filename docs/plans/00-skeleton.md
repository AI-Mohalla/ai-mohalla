# Plan 00 — Initial goal-to-answer slice

## Status and purpose

The initial slice is implemented in `apps/api` and `apps/web`. Preserve this plan as the development scope and acceptance reference. The [architecture guide](../architecture.md) describes the current implementation; the [roadmap](../roadmap.md) tracks later work.

## Goal

Prove the product principle with the smallest useful loop: a user submits a goal and preference; the backend selects a registered capability, executes it, persists the outcome and returns an answer with useful transparency.

## Acceptance criteria

- A user can submit a goal with Quality, Speed, Cost or Balanced priority.
- Routing happens in the backend using registry metadata. The web app does not choose a model.
- Cost and Quality select different seeded capabilities.
- Results include a trace identifying the capability, selection reason, provider, latency and relative cost tier.
- New capabilities/providers can be integrated without changing the public goal/preference contract.
- Invalid input is rejected; provider failures produce understandable failed runs; database write failures do not appear as saved successes.
- Mock mode and isolated tests allow development without hosted database credentials or paid model calls.

## Implementation boundaries

The loop is heuristic task understanding → metadata scoring → one provider call → pass-through evaluation → persistence and delivery. The two seed entries are Mohalla Fast and Mohalla Strong, using models configured by `MOHALLA_FAST_MODEL` and `MOHALLA_STRONG_MODEL`.

The minimal HTTP surface is `GET /health`, `GET /v1/capabilities` and `POST /v1/runs`. Backend code uses FastAPI, Pydantic, SQLAlchemy and Alembic. The UI uses Next.js and TypeScript. SQLite supports local development and tests; Postgres is supported for hosted/shared use.

Authentication, user accounts, developer API keys, real evaluation, fallback, multiple providers, tools/agents, multi-step workflows, billing and production deployment are separate slices.

## Verification and limits

Use the root README's test/build commands. The backend suite covers preference selection, validation, persistence, provider errors, URL configuration and migration round trips. Manually verify the web form, error feedback and trace at desktop and mobile sizes after UI changes.

Mock success does not verify a live model or hosted database. Static capability tiers do not establish real quality/cost/latency improvements. Treat those as later evaluation work.
