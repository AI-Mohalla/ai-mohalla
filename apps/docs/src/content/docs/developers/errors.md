---
title: "Handle API and execution errors"
description: "Recover from rejected requests, failed executions, and incomplete streams."
---

Check the HTTP status, then inspect the saved execution or terminal stream event. A single run can return HTTP 200 with `status: failed`. Workflow and Labs creation can return HTTP 202 while the work is still pending.

| Status | Meaning and next action |
| --- | --- |
| 401 | Session is missing, expired, or revoked. Sign in again. |
| 402 | Insufficient credits for the requested Chat or workflow operation. The Chat stream can also report this in an `error` event after HTTP 200. |
| 403 | The write was rejected by origin checks or an applicable plan limit. Read the response detail. |
| 404 | The record is missing or unavailable to the current account. |
| 409 | The request conflicts with saved state, such as an active run, mismatched idempotency key, or an execution that is no longer waiting for approval. |
| 415 | Send `Content-Type: application/json` for protected writes, including empty JSON requests such as logout. |
| 422 | Fix invalid request data. Framework validation errors have an array of `loc`, `msg`, and `type` entries under `detail`. |
| 429 | An endpoint rate limit was reached. Honor `Retry-After` when supplied. |
| 503 | Database work could not complete. Check saved state before reissuing execution. |

## Recover after a timeout or disconnect

Use [run history](/developers/workspace-and-labs/#tasks) with the original single-run idempotency key to identify accepted work. A run with unknown delivery may already have reached the provider. For Chat, retrieve the conversation. For Labs and workflows, retrieve the saved comparison or execution and check its status. Workflow reruns and new Chat sends create additional execution work.

Provider failures can be recorded in the result even when the API request succeeded. Inspect traces and per-attempt outcomes. Policy-controlled fallback is bounded and differs by surface. Keep partial and failed results visible to users.

The `X-Request-ID` response header can help correlate logs. Share it along with a saved record ID when reporting an issue.
