---
title: "Get started"
description: "Open a running instance or launch a safe local preview."
---

## Have access to a running instance?

Open the address given to you by the person running Mohalla, then follow [your first goal](/using/your-first-goal/). You do not need the repository or provider credentials to use an already-running interface.

## Run the local preview

These steps are for someone setting up an instance. You need the AI Mohalla repository, Python 3.12 or later, uv, Node.js compatible with the web app, and pnpm. The docs website is independent and does not need to run alongside the product.

Start with SQLite and the mock provider. This keeps the first run independent of hosted services and paid model calls.

### 1. Start the API

From the repository root, in one terminal:

```bash
cd apps/api
uv sync --locked --group dev
export APP_ENV=development
export PROVIDER_MODE=mock
export DATABASE_URL=sqlite+pysqlite:///./mohalla.db
export OPENAI_API_KEY=""
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Wait for `Application startup complete`. Check [API health](http://127.0.0.1:8000/health); the expected response is `{"status":"ok"}`.

:::caution[Use a fresh local database for this walkthrough]
Apply the migration before the first API startup. If tables already exist without an Alembic revision, review that database before running the initial migration. Do not delete an existing database just to bypass a migration error.
:::

### 2. Start the interface

In a second terminal, also starting from the repository root:

```bash
cd apps/web
pnpm install --frozen-lockfile
pnpm dev
```

Open [the local interface](http://localhost:3000). Keep both terminals running.

### 3. Try your first goal

Ask: **“Explain AI orchestration using an everyday analogy.”** Select **Cost** and submit. Then try **Quality** and compare the capability in the run details.

In mock mode, you receive a labeled demo response rather than an AI-generated answer. This verifies the form and selection loop. Follow [your first goal](/using/your-first-goal/) for the rest of the experience.

## Connect a real model later

The instance operator must set `PROVIDER_MODE=live` and configure `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `MOHALLA_FAST_MODEL`, and `MOHALLA_STRONG_MODEL` on the backend. A key alone does not enable live calls. Live mode refuses missing credentials instead of substituting demo output. Real calls may incur provider charges. Keep provider keys out of browser code and request examples.

Existing capability rows do not change automatically when model settings change. [Troubleshooting](/help/troubleshooting/) explains this and common startup errors.


## Start the Labs worker

For saved comparisons, start a third terminal with the same backend environment and database:

```bash
cd apps/api
uv run python -m app.worker
```

Then open **Experiment Labs** in the workspace. See [the Labs guide](/using/experiment-labs/) for configuration, cancellation, assessments and exports.
