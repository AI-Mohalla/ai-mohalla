---
title: "Handle errors & failed runs"
description: "Distinguish request errors, execution failures and storage failures."
---

Handle the HTTP response first, then the run status. The two describe different stages of the request.

| Outcome | Meaning | Client action |
| --- | --- | --- |
| HTTP 200, `status: succeeded` | The run produced and saved an output | Read `output` and optional `trace` |
| HTTP 200, `status: failed` | Selection or execution failed and a failed run was saved | Read `error`; `trace` may be null |
| HTTP 422 | Request validation failed | Fix the input before retrying |
| HTTP 503 during run creation | The backend could not complete database work/save the run | Report temporary failure; be careful about retrying execution |
| Connection error or another non-2xx response | The service, proxy, or request failed outside the normal run flow | Handle as a transport/service error |

## A failed run is a valid response

The shape below is illustrative; the message depends on the failure:

```json
{
  "run_id": "example-run-id",
  "status": "failed",
  "output": "",
  "error": "No capabilities are available. Please try again later.",
  "trace": null
}
```

Provider failures after selection normally have a trace. No fallback runs automatically. Unknown internal exception details are not sent back to the client.

## Validation failures

Goals must be nonempty after whitespace trimming and at most 20,000 characters. The optional preference must be `quality`, `speed`, `cost`, or `balanced`. FastAPI returns a `detail` array describing validation errors. Consult the generated `HTTPValidationError` schema rather than depending on one exact English error string.

## Persistence failures

A run creation database error returns HTTP 503 with a short `detail` message. The provider may already have completed before saving failed. Repeating the request can call the provider again and incur another charge.

## Retry and timeout behavior

This preview has no idempotency keys, automatic retries, or cancellation endpoint. A client timeout does not guarantee a run was never saved. Do not implement blind retries of paid or important tasks without considering duplicate execution.

Provider timeouts, HTTP errors, malformed responses and empty answers become failed runs. Show a useful error to the caller and keep their original goal available for recovery.

## Authentication

HTTP 401 means the session is missing, expired or revoked; sign in again. HTTP 403 rejects an untrusted Origin or cross-site write. HTTP 415 requires `Content-Type: application/json` on writes, including logout. Signup returns 409 if the account cannot be created with that email; try signing in. HTTP 429 on login/signup includes `Retry-After`; wait before retrying. No automatic password recovery is available yet.
