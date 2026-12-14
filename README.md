# AI Mohalla

Adaptive AI orchestration: users ask for outcomes, not models.

- Product context: [AI_Mohalla_Application_Context.md](AI_Mohalla_Application_Context.md)
- Contributor onboarding and development context: [docs/project-context.md](docs/project-context.md)
- Contributor guides and public documentation plan: [docs/README.md](docs/README.md)
- Product documentation website: [apps/docs/README.md](apps/docs/README.md)

## Run the skeleton

Copy [`.env.example`](.env.example) to `.env`. The defaults `APP_ENV=development` and `PROVIDER_MODE=mock` use SQLite and demo output without hosted services. To use **Supabase Postgres**, set `DATABASE_URL` to the connection URI from your project's Connect dialog. Local credentials are never included in the repository.

Optional local Docker Postgres is in `infra/docker-compose.yml` if you are not using Supabase.

From the repository root, start the API in one terminal:

```bash
cd apps/api
uv sync --locked --group dev
uv run alembic upgrade head
uv run -m app
```

In a second terminal, also starting from the repository root:

```bash
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:3000. For cross-site navigation, set `NEXT_PUBLIC_DOCS_URL` in `apps/web/.env.local` before building (see `apps/web/.env.example`). The docs app uses `PUBLIC_APP_URL` for its logo link back to the landing page and `PUBLIC_DOCS_URL` for its canonical origin (see `apps/docs/.env.example`). Local defaults use ports 3000 and 4321; set the real public URLs before hosting. The UI proxies `/backend/*` to the API on port 8000.

In development, the API also creates tables on startup if they are missing, then seeds two capabilities (`Mohalla Fast`, `Mohalla Strong`). Production startup does neither. Set `ROUTING_POLICY=legacy_rules` to reproduce the seeded cost-versus-quality routing example. Apply migrations before the first startup of a new database. Startup table creation is a development convenience and does not record an Alembic revision; do not run the initial migration over tables already created this way. Keep any existing database and review its schema before adopting migration tracking.

If startup fails with `tenant/user not found`, Supabase's shared pooler cannot match the configured host and username to a project. Open your project's **Connect** dialog, select **Session pooler**, and copy the entire URI into the repo-root `.env` as `DATABASE_URL`. Replace only the password placeholder with your database password (URL-encode reserved characters). Keep the dashboard's exact pooler hostname and `postgres.<project-ref>` username; do not guess the cluster index or region. Restart the API after updating `.env`. See [Supabase's troubleshooting guide](https://supabase.com/kb/troubleshooting/tenant-or-user-not-found).

To run immediately without Supabase, use the following from the repository root. The inline database override takes precedence over `.env` and stores local runs in `apps/api/mohalla.db`:

```bash
cd apps/api
APP_ENV=development PROVIDER_MODE=mock DATABASE_URL=sqlite+pysqlite:///./mohalla.db uv run -m app
```

Check [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) after startup completes. It should return `{"status":"ok"}`. The web app's `/backend/*` proxy expects the API on port 8000 by default. SQLite is a separate local database; it does not sync to Supabase. Use `PROVIDER_MODE=mock` for demo responses.

## Accounts and sessions

### Vercel frontend and Render API

- Deploy `apps/api` as a Render web service. Use `uv run uvicorn app.main:app --host 0.0.0.0 --port "$PORT"` as its start command. Follow the migration and catalog provisioning commands below for the connected database.
- In the Vercel project for `apps/web`, set `API_URL` in the Production environment to the Render FastAPI service's public HTTPS origin, such as `https://your-api.onrender.com`. Use the bare origin and redeploy Vercel after saving it.
- Check `/v1/plans` directly on the Render API and `/backend/v1/plans` on the Vercel site. Both should return JSON with HTTP 200. A direct Render 404 indicates the wrong service or an API deployment missing that route. If Render returns 200 and Vercel returns 404, check the deployed Vercel rewrite target. The workflow templates route also requires a valid sign-in session.

### Sign in

Open `/signup` to create an email/password account, or `/login` to sign in. Passwords require 12–128 characters. Goal submission requires a signed-in session; an interrupted goal is kept in the browser tab while signing in. The header provides sign-out. Sessions last seven days and are revoked on sign-out. New runs store their owner; existing runs remain unowned and are not exposed by account-owned history.

Apply the new migration before restarting an existing API: from `apps/api`, run `uv run alembic upgrade head`. For databases created by development startup without Alembic, first verify that capabilities/runs match migration `0001`, then stamp `0001` before upgrading; do not stamp a schema that has not been verified. Development startup creates missing tables but does not add columns to existing tables.

Auth uses the configured database, including Supabase Postgres when selected; it does not use Supabase Auth. No new keys are needed. Passwords use salted scrypt hashes; only hashes of opaque session tokens are stored. Cookies are HttpOnly/SameSite=Lax and Secure in production. Configure `CORS_ORIGINS` with the exact web origin, use HTTPS in production and serve the web proxy and cookies from the same origin. Login/signup have a per-worker limit of ten attempts per IP per minute; configure a shared edge limiter and trusted proxy handling before hosting multiple workers. Email verification, password reset, OAuth, MFA and developer API keys remain future work.

## Runtime and provider configuration

`PROVIDER_MODE=mock` deliberately uses the mock adapter even if a provider key exists. To enable live calls, set `PROVIDER_MODE=live`, configure `OPENAI_API_KEY`, and restart the API. Live mode fails configuration validation if credentials are missing; it never substitutes mock output. Existing setups that previously activated live calls by setting only a key must now set the mode explicitly.

`PROVIDER_TIMEOUT_SECONDS` is a per-provider-call timeout (default 60, greater than 0 and at most 120), not a total run deadline. There are no automatic retries. The OpenAI-compatible adapter internally normalizes token usage, safe response identifiers and categorized errors. Missing usage stays unknown; these metadata fields are persisted in execution records and exposed in owned run details.

`APP_ENV=production` additionally requires live mode, Postgres and an HTTPS provider URL without embedded credentials/query parameters. Startup validates every available catalog entry and rejects unknown/mock providers or missing model identifiers. It does not connect to a model as a readiness probe. Apply migrations and provision all production catalogs (`capabilities`, `model_registry`, `subscription_plans`, `credit_packs`, and the 7 system `workflow_templates`) explicitly before startup, from `apps/api`:

```bash
uv run alembic upgrade head
uv run python -m app.registry.seed --all
```

Running `uv run python -m app.registry.seed` without `--all` seeds only capabilities if empty; `--all` safely inserts missing models, subscription plans, credit packs, and workflow templates without overwriting customized database rows.

### Billing, Razorpay, and workflow engine settings

- `PAYMENT_MODE` defaults to `sandbox` for local checkout verification and webhook testing. Setting `PAYMENT_MODE=live` requires `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` (never exposed in `NEXT_PUBLIC_*` variables or API payloads).
- Workflow engine guardrails (`WORKFLOW_MAX_ITERATIONS`, `WORKFLOW_MAX_EXECUTION_SECONDS`, plus schema cap of 100 nodes / 300 edges per graph) bound conditional feedback loops, graph size, and execution timeouts.
- For production databases (Postgres / Supabase), schedule automated daily `pg_dump` or managed Supabase snapshots **before** running `alembic upgrade head` across revisions `0001`–`0009`, and restrict worker processes behind HTTPS and strict `CORS_ORIGINS`.

These startup guards are not a production release certification: durable multi-worker distributed workflow scheduling, live provider smoke testing, and external penetration testing remain release gates before handling public paid traffic.

## Tests

```bash
cd apps/api
uv run --locked pytest
```

Tests force in-memory SQLite and the mock provider regardless of local credentials. They cover routing, request validation, run persistence, failure handling, provider response parsing, URL configuration, and migration round trips. No external model or database is used.

Check the frontend from `apps/web` with `pnpm build`. Production dependency audit: `pnpm audit --prod`. The PostCSS override in `package.json` keeps Next.js's CSS dependency on a patched release; update it alongside dependency reviews.

## Add a capability

Register metadata in the `capabilities` table (or extend the seed in `apps/api/app/registry/catalog.py`) and point `provider_key` at an adapter in `apps/api/app/providers`. Do not change `POST /v1/runs` or the web form contract.

## Product documentation site

The public guides for regular users and API consumers live in `apps/docs`, separate from contributor documentation in `docs/`. The site runs independently of the product:

```bash
cd apps/docs
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:4321. This app requires Node.js 22.23.4 or later. Use `pnpm check` and `pnpm build` to validate it; `pnpm preview` serves the built site with search. For API changes, run `pnpm api:generate` and `pnpm api:check` after installing backend dependencies. See the [docs app README](apps/docs/README.md) for authoring and deployment instructions. No hosted documentation URL is configured yet.

## Integrated workspace and Experiment Labs

Open `/app` for text tasks, `/app/history` for saved tasks, and `/app/labs` for explicit comparisons. The homepage remains public; workspace records are account-owned. Run `uv run alembic upgrade head` before starting an existing database. Development table creation does not add the new `runs.active_owner` column.

An earlier release used revision `0005` for routing settings, execution attempts, and provider quotas. The current migration chain uses `0005` for plans, subscriptions, credit balances, and usage records. If an old deployment fails in `0008` with `NoSuchTableError: usage_records`, deploy the updated code and rerun the normal upgrade. The updated `0008` creates the missing foundation tables before applying billing changes.

If an upgrade from `0002` fails with `relation "experiments" already exists`, development startup may have created the new tables before Alembic recorded them. Deploy the updated migration and rerun `uv run alembic upgrade head` from `apps/api`. Migration `0003` validates and adopts matching existing tables, preserves their records, and creates missing tables, indexes and the task admission column. It stops with a schema mismatch error if existing columns or required constraints differ. Review that mismatch before proceeding. Alembic must complete the migration to advance its revision.

Tasks remain synchronous and support an optional `Idempotency-Key` header. One task can run per account at a time. Saved details include the requested/reported model, adapter, configuration, usage (including unknown values), and attempt outcome. Expired interrupted tasks are reconciled when records are read or the worker runs; they are never automatically reissued.

Labs needs a dedicated worker in a third terminal, using the **same environment and database as the API**:

```bash
cd apps/api
uv run python -m app.worker
```

Comparisons persist before execution and continue independently of the browser. The local prototype supports one active comparison per account, 2–3 configurations, 1–3 repetitions, and sequential calls. The default output limit is 2,048 tokens (maximum 4,096); each call is capped at the smaller of 60 seconds and `PROVIDER_TIMEOUT_SECONDS`. The comparison deadline is ten minutes from submission, including queue time. Start one worker initially. With no worker, jobs remain queued until cancellation or deadline recovery. A worker lease expires after 30 seconds without its five-second heartbeat; recovery marks in-flight results uncertain and cancels undispatched work. It does not replay it.

Human assessments, valid-JSON checks, and case-sensitive phrase checks are recorded separately from execution. JSON exports contain permitted task text and outputs; treat them as private. No monetary prices or correctness guarantees are inferred.

### Configure the Anthropic adapter

Set `ANTHROPIC_API_KEY` and an explicit supported `ANTHROPIC_MODEL` in the backend environment, then provision the extra capability:

```bash
cd apps/api
uv run python -m app.registry.seed --add-anthropic
```

This adds `anthropic-general` without overwriting existing catalog entries. Model tiers are configured priors, not benchmark results. Live mode requires credentials for the selected provider; production startup validates all available entries. The Anthropic adapter uses Messages API `2023-06-01`, bounded `max_tokens`, and no retries. OpenAI-compatible models must support Chat Completions with `temperature` and `max_tokens`. The catalog is deliberately operator-curated; unsupported models are not automatically discovered.

The adapter is covered by mocked contract tests. Live provider smoke tests, Postgres concurrency verification, and independent-user acceptance remain release gates; no paid calls are performed by default tests. This is a controlled prototype, not shared paid production hosting.

## BYOK Credentials, Local Ollama & Live Streaming (Phase 9)

Users can connect their own OpenAI, Anthropic, or Gemini API keys — or enable local open-weight models via Ollama — directly in **Settings (`/app/settings`)** without changing server defaults (`PROVIDER_MODE=mock`, `PAYMENT_MODE=sandbox`):

- **Encrypted BYOK Vault (`/v1/providers/configs`)**: Keys are encrypted at rest via `CREDENTIAL_ENCRYPTION_KEY` (authenticated HMAC-SHA256 stream cipher in `app/providers/crypto.py`), stored per user in `user_provider_configs` (Migration `0010`), and masked (`key_hint`) on all API responses.
- **Live Inference Validation**: `POST /v1/providers/configs/{provider_key}/validate` runs a real inference probe (`gpt-4o-mini`, `claude-3-5-haiku-20241022`, `gemini-2.5-flash`, or selected Ollama model) and surfaces `validated` / `failed` status.
- **Local Ollama Discovery**: Configure `OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`), click **Discover Models** (`GET /v1/providers/ollama/models`), and enable local models cleanly across Chat Mode routing and Developer Mode nodes.
- **Streaming Chat SSE**: Chat Mode streams real-time token deltas and step status via `POST /v1/chat/sessions/{session_id}/messages/stream`.
