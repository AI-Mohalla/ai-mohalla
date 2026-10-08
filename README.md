# AI Mohalla

Adaptive AI orchestration: users ask for outcomes, not models.

- Product context: [AI_Mohalla_Application_Context.md](AI_Mohalla_Application_Context.md)
- Engineering notes: [docs/README.md](docs/README.md)

## Run the skeleton

Copy [`.env.example`](.env.example) to `.env`. Leave `OPENAI_API_KEY` empty to use the mock provider.

```bash
docker compose -f infra/docker-compose.yml up -d

cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

cd apps/web
pnpm install
pnpm dev
```

Open http://localhost:3000. The UI proxies `/backend/*` to the API on port 8000.

The API also creates tables on startup if they are missing, then seeds two capabilities (`Mohalla Fast`, `Mohalla Strong`). Cost vs quality preferences should select different capabilities.

## Tests

```bash
cd apps/api
uv run pytest
```

## Add a capability

Register metadata in the `capabilities` table (or extend the seed in `apps/api/app/registry/catalog.py`) and point `provider_key` at an adapter in `apps/api/app/providers`. Do not change `POST /v1/runs` or the web form contract.
