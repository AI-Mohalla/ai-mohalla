---
title: "API quickstart"
description: "Submit your first goal from curl, Python or JavaScript."
---

The API lets applications submit the same goal/preference contract as the interface. This guide is for developers **consuming** Mohalla, not for contributors changing its internals.

## Connect to an instance

Use the base URL supplied by your instance operator. Local examples use `http://127.0.0.1:8000`; follow the [local quickstart](/start/quickstart/) if no instance is running.

Goal submission requires an email/password account and a session cookie. New runs belong to the signed-in user. Client API keys and password recovery are not implemented. An OpenAI-compatible provider key is backend configuration, not a Mohalla client API key.

### Check liveness

```bash
curl --fail-with-body http://127.0.0.1:8000/health
```

Expected: `{"status":"ok"}`. This endpoint does not check database or model readiness.

### Sign in

Create an account at `/signup` on the web app, then sign in from your client. Replace the example credentials; do not commit real passwords or cookie files.

```bash
curl --fail-with-body -c /tmp/mohalla-cookies http://127.0.0.1:8000/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"your-long-unique-passphrase"}'
```

Sessions expire after seven days. `GET /v1/auth/me` returns the current user; `POST /v1/auth/logout` with JSON `{}` revokes the session. Login/signup allow ten attempts per IP per minute per API worker, returning 429 with Retry-After when exceeded. Signup uses the same fields at `POST /v1/auth/signup` and immediately signs in. Passwords require 12–128 characters. Email addresses are not verified yet.

### Submit a goal

```bash
curl --fail-with-body -b /tmp/mohalla-cookies http://127.0.0.1:8000/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"goal":"Explain orchestration in one paragraph.","preference":"cost"}'
```

The response has `run_id`, `status`, `output`, `error`, and `trace`. Inspect `status` even after HTTP 200: a provider failure is represented as a failed run.

## JavaScript

```javascript
// Sign in through the web app before submitting.
const response = await fetch('/backend/v1/runs', {
  credentials: 'include',
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    goal: 'Explain orchestration in one paragraph.',
    preference: 'balanced',
  }),
});
if (!response.ok) throw new Error(`Mohalla returned HTTP ${response.status}`);
const run = await response.json();
if (run.status !== 'succeeded') throw new Error(run.error || 'The run failed');
console.log(run.output);
```

This browser example uses the built-in same-origin proxy after signing in through the web app. Server-side JavaScript must explicitly retain and send the login response cookie. Browser integrations also require the operator to allow the browser origin through `CORS_ORIGINS`. The built-in web app uses a same-origin `/backend/*` proxy; that prefix is not part of the API’s own routes.

## Python

With `httpx` installed in your client environment:

```python
import httpx

with httpx.Client(timeout=90.0) as client:
    login = client.post('http://127.0.0.1:8000/v1/auth/login',
                       json={'email': 'you@example.com', 'password': 'your-long-unique-passphrase'})
    login.raise_for_status()
    response = client.post(
        'http://127.0.0.1:8000/v1/runs',
        json={'goal': 'Explain orchestration in one paragraph.', 'preference': 'cost'},
    )
    response.raise_for_status()
    run = response.json()
    if run['status'] != 'succeeded':
        raise RuntimeError(run['error'] or 'The run failed')
    print(run['output'])
```

The client timeout is an example, not a service guarantee. Provider execution has a configured 60-second timeout and additional time is needed for routing and storage. A timeout at the client does not prove that the server stopped processing or saving the run.

## Next steps

Read [capability discovery](/developers/capabilities/), [error handling](/developers/errors/), and the [generated API reference](/developers/reference/). The preview has no streaming, idempotency key, run-history endpoint, or request cancellation API.
