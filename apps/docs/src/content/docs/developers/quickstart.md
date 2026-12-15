---
title: "API quickstart"
description: "Authenticate with a session cookie and submit a single text run."
---

Use the API origin supplied by your instance operator. Local examples use `http://127.0.0.1:8000`. The same-origin web proxy uses `/backend` before API paths.

## Check liveness and sign in

```bash
BASE=http://127.0.0.1:8000
COOKIE_JAR="$(mktemp)"
curl --fail-with-body "$BASE/health"

curl --fail-with-body -c "$COOKIE_JAR" "$BASE/v1/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"you@example.com","password":"your-long-unique-passphrase"}'
```

Use credentials from an account created at `/signup` in the web app or with `POST /v1/auth/signup` using the same JSON fields. Save the session cookie securely. `GET /v1/auth/me` checks the current session. `POST /v1/auth/logout` with JSON `{}` revokes it. Sessions last seven days.

## Submit a single run

```bash
curl --fail-with-body -b "$COOKIE_JAR" "$BASE/v1/runs" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: example-goal-001' \
  -d '{"goal":"Explain orchestration in one paragraph.","preference":"balanced"}'
```

The request waits for a result. Inspect `status` even after HTTP 200. A successful response includes `output`; a saved failure includes `error`. Use a distinct idempotency key for each new logical run.

## Call from the web app

For a client running on the product's origin, sign in first and use its built-in proxy.

```javascript
const response = await fetch('/backend/v1/runs', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'Idempotency-Key': crypto.randomUUID(),
  },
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

Retain the same key if retrying the same logical run. A browser client on a separate origin needs an operator-approved CORS origin, a same-site deployment, and `credentials: 'include'`. The API rejects browser writes marked cross-site even when the origin is allowed. Server-side clients must preserve cookies from login across requests. Provider credentials are configured separately in [Settings](/using/providers-and-billing/).

Continue with the [Chat and workflow API](/developers/chat-and-workflows/), [History and Labs API](/developers/workspace-and-labs/), or the [generated reference](/developers/reference/).
