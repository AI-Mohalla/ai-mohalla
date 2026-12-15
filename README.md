# AI Mohalla

AI Mohalla is a workspace for routed AI chat, visual workflows, and controlled model comparisons. Give Chat Mode an outcome and a priority, build a versioned graph in Developer Mode, or compare selected configurations in Experiment Labs.

| Resource | Audience |
| --- | --- |
| [Product guides and HTTP API documentation](apps/docs/README.md) | Workspace users and API consumers |
| [Project context](docs/project-context.md), [architecture](docs/architecture.md), and [roadmap](docs/roadmap.md) | Contributors |
| [Application context](AI_Mohalla_Application_Context.md) | Product direction and long-term vision |

## Run locally

Install Python 3.12 or later, uv, Node.js, and pnpm. Use Node.js 22.23.4 or later if you also plan to run the documentation site.

Copy the root [environment template](.env.example) to `.env` for local overrides. The defaults use development mode, SQLite, mock inference, and sandbox checkout. Keep keys and connection strings in local environment files or deployment secrets.

Start the API from the repository root.

```bash
cd apps/api
uv sync --locked --group dev
uv run alembic upgrade head
uv run -m app
```

From the root in a second terminal, start the web app.

```bash
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Open [the web app](http://localhost:3000) and create an account. Explore Chat, Templates, Developer Mode, History, and Settings. The web app proxies `/backend/*` to the API at `http://127.0.0.1:8000` by default. Check [API liveness](http://127.0.0.1:8000/health) or open the [live API schema UI](http://127.0.0.1:8000/docs).

To process Experiment Labs comparisons, start a separate terminal with the same API settings and database.

```bash
cd apps/api
uv run python -m app.worker
```

## Configure or deploy an instance

See the [runtime and deployment guide](docs/runtime.md) for database migrations, provider settings, payment modes, hosting, and troubleshooting. Review the [roadmap](docs/roadmap.md) before using a deployment for shared paid traffic.

## Verify changes

Run each check from its app directory.

| Directory | Command |
| --- | --- |
| `apps/api` | `uv run --locked pytest` |
| `apps/web` | `pnpm build` |
| `apps/docs` | `pnpm api:check`, `pnpm check`, `pnpm build` |

The backend suite uses in-memory SQLite and mocked provider connections. If your local configuration overrides the OpenAI-compatible endpoint or payment mode, pin the test defaults with `OPENAI_BASE_URL=https://api.openai.com/v1 PAYMENT_MODE=sandbox uv run --locked pytest`. Generate API reference changes with `pnpm api:generate` in `apps/docs`. For public documentation authoring, preview, and publishing, follow the [docs app README](apps/docs/README.md).
