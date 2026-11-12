# AI Mohalla

Adaptive AI orchestration: users ask for outcomes, not models.

- Product context: [AI_Mohalla_Application_Context.md](AI_Mohalla_Application_Context.md)
- Contributor onboarding and development context: [docs/project-context.md](docs/project-context.md)
- Contributor guides and public documentation plan: [docs/README.md](docs/README.md)
- Product documentation website: [apps/docs/README.md](apps/docs/README.md)

## Run the skeleton

Copy [`.env.example`](.env.example) to `.env`. The default SQLite database works without a database service. To use **Supabase Postgres**, set `DATABASE_URL` to the connection URI from your project's Connect dialog. Leave `OPENAI_API_KEY` empty to use the mock provider. Local credentials are never included in the repository.

Optional local Docker Postgres is in `infra/docker-compose.yml` if you are not using Supabase.

From the repository root, start the API in one terminal:

```bash
cd apps/api
uv sync --locked --group dev
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, also starting from the repository root:

```bash
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Open http://localhost:3000. The UI proxies `/backend/*` to the API on port 8000.

The API also creates tables on startup if they are missing, then seeds two capabilities (`Mohalla Fast`, `Mohalla Strong`). Cost vs quality preferences should select different capabilities. Apply migrations before the first startup of a new database. Startup table creation is a development convenience and does not record an Alembic revision; do not run the initial migration over tables already created this way. Keep any existing database and review its schema before adopting migration tracking.

If startup fails with `tenant/user not found`, Supabase's shared pooler cannot match the configured host and username to a project. Open your project's **Connect** dialog, select **Session pooler**, and copy the entire URI into the repo-root `.env` as `DATABASE_URL`. Replace only the password placeholder with your database password (URL-encode reserved characters). Keep the dashboard's exact pooler hostname and `postgres.<project-ref>` username; do not guess the cluster index or region. Restart the API after updating `.env`. See [Supabase's troubleshooting guide](https://supabase.com/kb/troubleshooting/tenant-or-user-not-found).

To run immediately without Supabase, use the following from the repository root. The inline database override takes precedence over `.env` and stores local runs in `apps/api/mohalla.db`:

```bash
cd apps/api
DATABASE_URL=sqlite+pysqlite:///./mohalla.db uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Check [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) after startup completes. It should return `{"status":"ok"}`. The web app's `/backend/*` proxy expects the API on port 8000 by default. SQLite is a separate local database; it does not sync to Supabase. Leave `OPENAI_API_KEY` empty for demo responses.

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
