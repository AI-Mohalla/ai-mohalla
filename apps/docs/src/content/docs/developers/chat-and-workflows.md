---
title: "Chat and workflow API"
description: "Create a conversation, consume streaming events, and run a versioned workflow."
---

These examples assume the `BASE` and `COOKIE_JAR` variables and authenticated session from the [API quickstart](/developers/quickstart/).

## Create a conversation and send a message

```bash
curl --fail-with-body -b "$COOKIE_JAR" "$BASE/v1/chat/sessions" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Project notes","default_preference":"balanced"}'
```

Set `SESSION_ID` to the returned `id`. Send a message with `content` and an optional per-message `preference`; omitting it uses the session default.

```bash
curl --fail-with-body -N -b "$COOKIE_JAR" \
  "$BASE/v1/chat/sessions/$SESSION_ID/messages/stream" \
  -H 'Content-Type: application/json' \
  -d '{"content":"Draft a short project update with next steps."}'
```

Use `fetch` with a readable body for browser clients because the chat stream starts with a POST. Parse complete server-sent event frames across network chunks. The payload of each `data:` field is JSON.

| Event | What it carries |
| --- | --- |
| `user_saved` | The persisted user message ID. |
| `step_start` | Step index, total steps, title, model name, and provider key. |
| `delta` | A `text` fragment for display while work is in progress. |
| `done` | The saved `session`, `user_message`, and `assistant_message`. Inspect the assistant message status. |
| `error` | A `detail` message and, for insufficient credits, `status: 402`. It can arrive after HTTP 200. |

Treat a stream that ends without `done` as incomplete. Retrieve `GET /v1/chat/sessions/{session_id}` to reconcile saved messages. To receive one JSON response instead, POST the same body to `/v1/chat/sessions/{session_id}/messages`.

## Import and execute a workflow

Use `GET /v1/workflows/templates` to find templates. This example imports the AI Research Pipeline. Each import creates a workflow.

```bash
curl --fail-with-body -b "$COOKIE_JAR" \
  "$BASE/v1/workflows/templates/ai-research/import" \
  -H 'Content-Type: application/json' -d '{}'
```

Set `WORKFLOW_ID` to the imported workflow's `id`. The execute endpoint uses the current saved version.

```bash
curl --fail-with-body -b "$COOKIE_JAR" \
  "$BASE/v1/workflows/$WORKFLOW_ID/execute" \
  -H 'Content-Type: application/json' \
  -d '{"input_payload":{"prompt":"Outline a study of community garden participation."},"run_async":true}'
```

A 202 response contains the execution `id` and status. Poll `GET /v1/workflow-executions/{execution_id}` or subscribe to its `/events` endpoint. This GET stream emits `snapshot` on changes and `done` on completion, failure, cancellation, or an approval pause. If the stream closes first, read the latest execution before subscribing again.

- For `waiting_for_approval`, POST `{"decision":"approved","feedback":"Reviewed"}` to `/v1/workflow-executions/{execution_id}/approve`. Use `rejected` to reject.
- To request cancellation, POST `{}` to `/v1/workflow-executions/{execution_id}/cancel`.
- To rerun the previously executed version, POST `{}` to `/v1/workflow-executions/{execution_id}/rerun`. Include `input_payload` to replace the saved inputs.
- To build a graph from scratch, POST a `WorkflowGraph` to `/v1/workflows/validate`, then include it as `graph` when creating or updating the workflow. Each edge connects node keys. Node configs can reference prior outputs using expressions such as `{{researcher.output}}` in the AI Research Pipeline.

See the [API reference](/developers/reference/) for request fields and the [error guide](/developers/errors/) for execution recovery.
