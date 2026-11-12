---
title: "API quickstart"
description: "Submit your first goal from curl, Python or JavaScript."
---

The API lets applications submit the same goal/preference contract as the interface. This guide is for developers **consuming** Mohalla, not for contributors changing its internals.

## Connect to an instance

Use the base URL supplied by your instance operator. Local examples use `http://127.0.0.1:8000`; follow the [local quickstart](/start/quickstart/) if no instance is running.

The preview does not implement API authentication or per-user ownership. Do not expose an instance with paid provider credentials to untrusted callers. An OpenAI-compatible provider key is backend configuration, not a Mohalla client API key.

### Check liveness

```bash
curl --fail-with-body http://127.0.0.1:8000/health
```

Expected: `{"status":"ok"}`. This endpoint does not check database or model readiness.

### Submit a goal

```bash
curl --fail-with-body http://127.0.0.1:8000/v1/runs \
  -H 'Content-Type: application/json' \
  -d '{"goal":"Explain orchestration in one paragraph.","preference":"cost"}'
```

The response has `run_id`, `status`, `output`, `error`, and `trace`. Inspect `status` even after HTTP 200: a provider failure is represented as a failed run.

## JavaScript

```javascript
const response = await fetch('http://127.0.0.1:8000/v1/runs', {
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

Server-side JavaScript can use the instance URL directly. Browser integrations also require the operator to allow the browser origin through `CORS_ORIGINS`. The built-in web app uses a same-origin `/backend/*` proxy; that prefix is not part of the API’s own routes.

## Python

With `httpx` installed in your client environment:

```python
import httpx

with httpx.Client(timeout=90.0) as client:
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
