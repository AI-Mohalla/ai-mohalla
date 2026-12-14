---
title: "Troubleshooting"
description: "Find the next step when the interface, API or model is unavailable."
---

## The interface cannot connect

For a local instance, start the API on port 8000 and wait for startup to complete. Open [API health](http://127.0.0.1:8000/health). If it is unreachable, fix backend startup before retrying the interface.

The web app normally proxies `/backend/*` to `http://127.0.0.1:8000`. Its operator can set `API_URL` in the web app’s environment when the API runs elsewhere. Restart the web app after changing its configuration. A healthy docs website does not mean the product API is running.

## Supabase reports “tenant/user not found”

The operator should copy the full **Session pooler** connection URI from the project’s Supabase **Connect** dialog into backend `DATABASE_URL`. Preserve the exact hostname and project-qualified username. Replace only the password placeholder, encoding reserved characters as needed, then restart the API.

Do not guess a pooler hostname or remove the project reference from the username. For an independent local demo, use the SQLite/mock commands in the [quickstart](/start/quickstart/).

## I only see a demo response

The default `PROVIDER_MODE=mock` intentionally uses the mock adapter even if a key exists. The interface labels the result as a demo. To use a live model, ask the instance operator to set `PROVIDER_MODE=live`, configure backend credentials and suitable model IDs, then restart. Live mode refuses missing credentials; it does not fall back to mock. Never paste provider keys into a goal or browser-side integration.

## The selected model did not change after configuration

Capabilities are stored in the database and are seeded only when the entire catalog is empty. Changing `MOHALLA_FAST_MODEL` or `MOHALLA_STRONG_MODEL` does not update existing rows. The instance maintainer needs to review and update the relevant catalog entries; deleting a database is not a safe configuration workflow.

## The model times out or returns an error

Keep the goal and inspect the error. Tasks use one attempt by default. Catalog-aware API settings can permit fallback after definitive failures. The operator should check provider connectivity, credentials, model availability and account limits. An error does not mean a different preference will fix an unavailable provider.

## My request was rejected

Check that the goal has content and is no longer than 20,000 characters, and that the preference is valid. For API clients, read HTTP 422 validation details. See [error handling](/developers/errors/).

## The browser reports CORS errors

For a custom browser integration calling the API directly, the operator must include the browser’s origin in `CORS_ORIGINS`. The built-in interface avoids this by proxying requests through its own origin.

## What to share when reporting an issue

Include the operation, HTTP status or displayed message, whether you were in mock mode, and the run ID if one was returned. The API also returns an `x-request-id` header. Remove provider keys, database URLs, private goal content and other sensitive data before sharing logs.

## The backend rejects its runtime configuration

`PROVIDER_MODE=live` requires configured credentials and never substitutes mock output. `APP_ENV=production` additionally rejects mock execution, SQLite, non-HTTPS provider URLs and an unprovisioned or invalid catalog. The operator must explicitly migrate and provision the database; production startup does not create tables or seed entries. These checks do not mean that all production release gates are complete.

For a local demo, use `APP_ENV=development` and `PROVIDER_MODE=mock` as shown in the quickstart. Do not weaken the production configuration merely to hide a startup error.
