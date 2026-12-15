---
title: "Troubleshooting"
description: "Recover from sign-in, provider, streaming, workflow, and Labs issues."
---

| Symptom | What to check |
| --- | --- |
| The workspace cannot connect | Confirm the product and API are running. For local development, the defaults are ports 3000 and 8000. A working API returns `{"status":"ok"}` at `/health`. If only the web app fails, check its `API_URL` rewrite target. |
| Sign-in fails or expires | Check the email and password, then sign in again. Repeated attempts can trigger a temporary limit. |
| Chat shows demo output | Check **Settings** and the response trace for the effective source. The local default is mock inference. |

## Providers and interrupted responses

If a provider test fails, check its key, endpoint, selected model, and account status. For Ollama, check that the API host can reach the daemon and that the requested model is installed. When inference times out or a stream ends early, reopen the conversation or execution in **History** before trying again.

## Workflow and Labs status

For a workflow paused at **Waiting for approval**, open the execution and submit a decision. Validate the graph and check plan limits and available credits if a workflow cannot start. Inspect node logs for failures after it starts.

A Labs comparison can remain **Queued** until the worker is running. On a self-hosted instance, start the worker with the same database and runtime configuration as the API. A saved comparison can contain both successful and failed results.

When reporting an issue, include the affected page, approximate time, saved record ID, and request ID if available. Remove passwords, provider keys, cookies, and private input or output from logs.
