# Architecture overview

This describes the implemented skeleton in `apps/api` and `apps/web`.

## Conceptual flow

Matches the product flow in the application context, implemented as one run:

```text
UserGoal
  → UnderstandTask
  → SelectCapability  (reads CapabilityRegistry)
  → ExecuteViaProviderAdapter
  → EvaluateStub
  → DeliverOutcomePlusTrace
```

The web app is a client of the API. It must not call model providers or score capabilities.

## Intended repo layout

```text
ai-mohalla/
  AI_Mohalla_Application_Context.md
  docs/
  apps/
    api/                 # FastAPI orchestration service
    web/                 # Next.js App Router UI
  infra/
    docker-compose.yml   # optional local Postgres (this project uses Supabase)
```

Python and TypeScript stay separate. Share **contracts** via OpenAPI (`/v1/...`), not a shared runtime.

## API internals

```text
apps/api/app/
  domain/          # Task, Preference, Capability, Run, Trace
  registry/        # catalog of capabilities
  providers/       # adapter protocol + OpenAI + mock
  orchestration/   # understand → select → execute → evaluate
  api/             # HTTP only
  persistence/     # SQLAlchemy + Alembic → Supabase Postgres (SQLite in tests)
  observability/   # request id, latency, cost placeholders
  auth/            # boundary only in this slice (no real auth)
```

## Preferences

`quality` | `speed` | `cost` | `balanced`

Selection uses these as weights over capability tiers, not as a hard filter (unless nothing matches, then use a default general capability).
