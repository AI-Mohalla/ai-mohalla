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

In development, the API also creates tables on startup if they are missing, then seeds two capabilities (`Mohalla Fast`, `Mohalla Strong`). Production startup does neither. Cost vs quality preferences should select different capabilities. Apply migrations before the first startup of a new database. Startup table creation is a development convenience and does not record an Alembic revision; do not run the initial migration over tables already created this way. Keep any existing database and review its schema before adopting migration tracking.

If startup fails with `tenant/user not found`, Supabase's shared pooler cannot match the configured host and username to a project. Open your project's **Connect** dialog, select **Session pooler**, and copy the entire URI into the repo-root `.env` as `DATABASE_URL`. Replace only the password placeholder with your database password (URL-encode reserved characters). Keep the dashboard's exact pooler hostname and `postgres.<project-ref>` username; do not guess the cluster index or region. Restart the API after updating `.env`. See [Supabase's troubleshooting guide](https://supabase.com/kb/troubleshooting/tenant-or-user-not-found).

To run immediately without Supabase, use the following from the repository root. The inline database override takes precedence over `.env` and stores local runs in `apps/api/mohalla.db`:

```bash
cd apps/api
APP_ENV=development PROVIDER_MODE=mock DATABASE_URL=sqlite+pysqlite:///./mohalla.db uv run -m app
```

Check [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) after startup completes. It should return `{"status":"ok"}`. The web app's `/backend/*` proxy expects the API on port 8000 by default. SQLite is a separate local database; it does not sync to Supabase. Use `PROVIDER_MODE=mock` for demo responses.

## Accounts and sessions

Open `/signup` to create an email/password account, or `/login` to sign in. Passwords require 12–128 characters. Goal submission requires a signed-in session; an interrupted goal is kept in the browser tab while signing in. The header provides sign-out. Sessions last seven days and are revoked on sign-out. New runs store their owner; existing runs remain unowned and no history endpoint is exposed.

Apply the new migration before restarting an existing API: from `apps/api`, run `uv run alembic upgrade head`. For databases created by development startup without Alembic, first verify that capabilities/runs match migration `0001`, then stamp `0001` before upgrading; do not stamp a schema that has not been verified. Development startup creates missing tables but does not add columns to existing tables.

Auth uses the configured database, including Supabase Postgres when selected; it does not use Supabase Auth. No new keys are needed. Passwords use salted scrypt hashes; only hashes of opaque session tokens are stored. Cookies are HttpOnly/SameSite=Lax and Secure in production. Configure `CORS_ORIGINS` with the exact web origin, use HTTPS in production and serve the web proxy and cookies from the same origin. Login/signup have a per-worker limit of ten attempts per IP per minute; configure a shared edge limiter and trusted proxy handling before hosting multiple workers. Email verification, password reset, OAuth, MFA and developer API keys remain future work.

## Runtime and provider configuration

`PROVIDER_MODE=mock` deliberately uses the mock adapter even if a provider key exists. To enable live calls, set `PROVIDER_MODE=live`, configure `OPENAI_API_KEY`, and restart the API. Live mode fails configuration validation if credentials are missing; it never substitutes mock output. Existing setups that previously activated live calls by setting only a key must now set the mode explicitly.

`PROVIDER_TIMEOUT_SECONDS` is a per-provider-call timeout (default 60, greater than 0 and at most 120), not a total run deadline. There are no automatic retries. The OpenAI-compatible adapter internally normalizes token usage, safe response identifiers and categorized errors. Missing usage stays unknown; these new metadata fields are not yet stored or exposed in the run API.

`APP_ENV=production` additionally requires live mode, Postgres and an HTTPS provider URL without embedded credentials/query parameters. Startup validates every available catalog entry and rejects unknown/mock providers or missing model identifiers. It does not connect to a model as a readiness probe. Apply migrations and provision the catalog explicitly before startup, from `apps/api`:

```bash
uv run alembic upgrade head
uv run python -m app.registry.seed
```

The seed command only fills an entirely empty catalog; it never overwrites existing entries. These startup guards are not a production release certification: durable admission, spending controls and recovery still follow the [orchestration plan](docs/plans/01-orchestration-core.md).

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
