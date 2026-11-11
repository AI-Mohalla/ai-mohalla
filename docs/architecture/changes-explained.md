# Changes explained

This page explains the current uncommitted skeleton changes in simple language.
It is a companion to the more technical [architecture overview](overview.md).

## Short version

The project is still a small orchestration skeleton, but it is now easier to
run and test:

- Supabase Postgres is the recommended database for local development.
- SQLite remains available as a lightweight fallback and is used by tests.
- The API converts common database connection details automatically.
- Model-provider failures are turned into useful application errors.
- The web UI gives a clearer message when the API is not running.
- Automated tests now cover health, capability selection, and database URL
  handling.

These changes improve the development foundation without changing the product
idea: a user describes a goal, and the API chooses a suitable capability
according to the user's preference.

## What changed and why

### 1. Database setup now supports Supabase

**What changed**

- `DATABASE_URL` is now the main database setting.
- The default local fallback is a SQLite file.
- Supabase Postgres is documented as the recommended database.
- Local Docker Postgres is still available as an optional fallback.
- Local SQLite database files are ignored by Git.

See the [environment example](../../.env.example), [database module](../../apps/api/app/persistence/database.py),
and [setup instructions](../../README.md).

**Why**

The application needs a real shared database for normal development. Supabase
provides hosted Postgres, so developers do not have to run and maintain a
database container just to start the project. SQLite is still useful because
it starts instantly and is convenient for tests or offline work.

### 2. Database URLs are normalized in one place

**What changed**

The `Settings.sqlalchemy_database_url` property prepares a configured URL
before SQLAlchemy uses it:

- plain `postgresql://` URLs are changed to use the `psycopg` driver;
- Supabase URLs receive `sslmode=require` when it is missing;
- SQLite URLs are left as SQLite URLs.

Alembic migrations use this same normalized URL instead of maintaining a
second connection configuration.

**Why**

Different tools need slightly different connection details. Keeping that
conversion in configuration prevents the API and migrations from silently
using different databases or failing because the Postgres driver or SSL
setting was omitted.

In simple terms, this is an adapter between the connection string a developer
copies from a database service and the format the Python database tools
expect.

### 3. SQLite is configured correctly for tests

**What changed**

The database setup now:

- allows SQLite connections to be used across the test client and API code;
- uses a shared in-memory pool when tests request an in-memory database;
- enables connection health checks for non-SQLite databases;
- exposes `init_engine()` so tests can replace the normal database.

**Why**

Tests should not depend on a developer's Supabase project, network access, or
local database state. Each test run can use a temporary in-memory database,
while the same application code continues to use Supabase in normal
development.

### 4. Provider errors are easier to understand

**What changed**

The OpenAI-compatible adapter now reports three common failure categories:

- a timeout;
- an HTTP error returned by the provider;
- a general network/HTTP connection failure.

The original exception is retained as the cause for debugging, while the
message exposed to the application is short and understandable.

**Why**

Previously, a raw HTTP-library exception could leak implementation details or
be difficult to interpret. A user should be told whether to retry, check the
provider, or switch to a different preference such as Speed or Cost.

This is not a retry system yet. It is clearer error reporting at the provider
boundary.

### 5. The web error message is clearer

**What changed**

If the web app receives a non-success response from the API, it now tells the
developer to start the API on port 8000 and consult the README.

**Why**

The web app depends on the API; it cannot complete a run by itself. The new
message points to the most likely fix instead of only showing a status code.

### 6. Automated tests were added

The new tests use an in-memory SQLite database and verify:

- `GET /health` returns a healthy response;
- the seeded Fast and Strong capabilities are listed;
- a `cost` preference selects **Mohalla Fast**;
- a `quality` preference selects **Mohalla Strong**;
- a Supabase-style Postgres URL is converted to the `psycopg` format and
  requires SSL.

These tests protect the most important behavior in this slice: the API is
reachable, capabilities are available, preferences affect routing, and
database configuration is safe to use.

## Concepts in plain language

### API

The API is the backend doorway. The web app sends it a goal and a preference,
and the API returns the result and a trace of what happened.

### Capability

A capability is a named way to handle a goal. In this skeleton there are two:

- **Mohalla Fast**: cheaper and intended to respond quickly;
- **Mohalla Strong**: more expensive/slower, intended for higher quality.

They are catalog entries, not separate application routes. This means new
capabilities can be added to the registry without changing the web form.

### Provider adapter

A provider adapter is a small translation layer between this application and
an AI service. The rest of the application asks for a completion through a
common interface; only the adapter knows the provider's URL, request format,
and error types.

This keeps provider-specific details out of the API and orchestration code.

### Orchestration

Orchestration is the decision-making pipeline:

1. receive the user's goal;
2. understand what kind of task it is;
3. choose a capability using the preference;
4. call that capability through its provider adapter;
5. evaluate or record the result;
6. return the output and trace.

The important design choice is that the web app does not choose a model. The
backend owns that decision so the rules remain consistent for every client.

### Trace

A trace is the explanation attached to a run. It records details such as the
selected capability, the reason for selection, latency, cost tier, and whether
a fallback was used. It makes the system easier to understand and debug.

### Migration

A migration is a versioned database change. Alembic applies migrations in order
so a database schema can be created or updated consistently. The API's startup
table creation is useful for this skeleton, while Alembic is the path for
repeatable schema management as the project grows.

## How to run the current slice

For the normal setup:

1. Copy [`.env.example`](../../.env.example) to `.env`.
2. Put the Supabase connection string in `DATABASE_URL`.
3. From `apps/api`, run `uv sync --group dev`.
4. Apply migrations with `uv run alembic upgrade head`.
5. Start the API with the command in the [README](../../README.md).
6. Start the web app and open `http://localhost:3000`.

If Supabase is unavailable, set:

```bash
DATABASE_URL=sqlite+pysqlite:///./mohalla.db
```

The tests do not use either database. They replace the database with a
temporary in-memory SQLite database.

## What this change does not add yet

This work does not add real authentication, multiple-step workflows, a new
provider protocol, or production-grade retries. Those remain separate future
concerns. The goal here is a reliable, understandable foundation for building
them.
