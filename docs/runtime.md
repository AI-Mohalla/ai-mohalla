# Runtime configuration and deployment

Start with the local setup in the [repository README](../README.md). The repository-root `.env` overrides values from `apps/api/.env`. Process environment variables take precedence over both files. Next.js and Astro use their app-local environments.

## Database and migrations

SQLite defaults to `sqlite+pysqlite:///./mohalla.db`, relative to the API process directory. Run the API, Alembic, and Labs worker from `apps/api` to resolve that path consistently. Use `DATABASE_URL` for Postgres. [Docker Compose](../infra/docker-compose.yml) provides an optional local Postgres instance.

For Supabase Postgres, copy the Session pooler URI from the project's Connect dialog, including the host and `postgres.<project-ref>` username. Replace the password placeholder and URL-encode reserved characters. The API uses psycopg and supplies `sslmode=require` for recognized Supabase hostnames when SSL mode is omitted. For `tenant/user not found`, compare the full host and username to the current Connect dialog and restart both API and worker after correcting configuration.

Run `uv run alembic upgrade head` before first startup and after pulling migrations. The current chain ends at `0012`. Back up deployed databases before migration. Development startup creates missing tables and seeds catalogs, but table creation does not set Alembic's revision or upgrade existing columns. Inspect schemas created by startup or a pre-release migration branch before adopting or repairing migration tracking. Revision `0003` can adopt compatible existing tables, and revision `0008` repairs missing foundational billing tables from the earlier revision history.

## Inference, routing, and payments

| Setting | Behavior |
| --- | --- |
| `APP_ENV` | `development` creates missing tables and seeds catalogs on startup. `production` requires Postgres and live inference and expects migrated, provisioned data. |
| `PROVIDER_MODE` | `mock` uses demo server inference. `live` requires an OpenAI, Anthropic, Gemini, or Groq server credential or an operator provider definition file. Every enabled production capability needs a resolvable adapter and model ID. |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY` | Configure compatible cloud adapters. In live mode, `OPENAI_BASE_URL` must be an HTTP(S) URL without embedded credentials, a query, or a fragment. Production requires HTTPS. Set `ANTHROPIC_MODEL` and run `uv run python -m app.registry.seed --add-anthropic` to add its single-run/Labs capability. |
| `GROQ_API_KEY` | Enables server inference with GroqCloud in live mode. Run `uv run python -m app.registry.seed --all --add-groq` to provision the two GPT-OSS models for Chat, workflows, single runs, and Labs. Development startup adds the Chat and workflow models automatically. |
| `MOHALLA_FAST_MODEL`, `MOHALLA_STRONG_MODEL` | Default model IDs for initial capability seeding. Update existing catalog rows explicitly when changing their models. |
| `PROVIDER_TIMEOUT_SECONDS` | Per-call timeout, default 60 seconds and maximum 120 seconds. Execution surfaces can impose tighter bounds. |
| `OLLAMA_BASE_URL`, `CREDENTIAL_ENCRYPTION_KEY` | Default API-side Ollama endpoint and the stable secret used to encrypt account keys. Set a dedicated random secret in shared deployments. Keep it consistent across processes and backups. Changing the secret makes existing keys unreadable. |
| `ROUTING_POLICY`, `CATALOG_FACTS_PATH` | Select `catalog_aware` (default), `legacy_rules`, or `cheapest` for single runs and optionally load catalog facts from a JSON file. |
| `PROVIDER_CONFIG_PATH`, `PROVIDER_RPM`, `PROVIDER_RPD` | Operator JSON definitions for OpenAI-compatible endpoints and default quota values, 60 per minute and 1,000 per day. A provider definition can override these limits and refer to a process environment variable for its credential. |
| `WORKFLOW_MAX_ITERATIONS`, `WORKFLOW_MAX_EXECUTION_SECONDS` | Default loop and duration bounds of 5 iterations and 300 seconds. |
| `PAYMENT_MODE` | `sandbox` simulates checkout. `live` requires `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` in the API environment. |

Account-connected inference is resolved separately for Chat and Developer Mode and may use live credentials on a mock-mode server. Keep provider and payment secrets out of the frontend environment. Use an API host that can reach the configured providers and isolate access to internal network services before offering user-configurable endpoints on shared infrastructure.

## Provision and start

From `apps/api`, provision catalogs before starting the production web service.

```bash
uv run alembic upgrade head
uv run python -m app.registry.seed --all
uv run uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
```

Set `PORT` to the assigned service port. Provisioning seeds capabilities, models, plans, credit packs, and system templates using the registries' existing-row rules. Review available capability rows and provider configuration before startup. `/health` reports liveness only.

For an existing deployment switching to Groq as its sole server provider, disable capability rows for providers without credentials before starting production. The `groq` provider ID is built in. If an operator provider definition already uses that ID, give it a different ID and update its capability references before upgrading.

For a Vercel frontend, set `API_URL` to the bare HTTPS origin of the FastAPI service and redeploy. For any hosted deployment, set the API's `CORS_ORIGINS` to the exact allowed browser origins and serve the product proxy over HTTPS. Production cookies are secure. Validate the proxy with direct `/v1/plans` and web-origin `/backend/v1/plans`, then test signup, session reuse, and streamed responses. Start a dedicated Labs worker against the same database. Workflow background tasks execute inside the API process.

Set `NEXT_PUBLIC_DOCS_URL` for the web app and `PUBLIC_APP_URL` and `PUBLIC_DOCS_URL` for the static docs build. See [publishing the docs](../apps/docs/README.md).
