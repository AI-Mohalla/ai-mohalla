---
title: "History & Labs API"
description: "Retrieve owned tasks and operate saved bounded comparisons."
---

These endpoints use the same session cookie as task submission. There is no public developer API-key service. All writes require JSON and respect the origin checks. Owned reads return `Cache-Control: no-store`; another user's IDs return 404.

## Tasks

`POST /v1/runs` still accepts `goal` and `preference`. Send an optional `Idempotency-Key` header (1–128 characters) to identify one task. Reusing it with the same normalized task returns the saved result, or 409 with the admitted run ID while it is running. Reusing it with different content returns 409. Keys are retained with the task. One task may run per account at a time.

`GET /v1/runs?limit=20` returns `items` and `next_cursor`. Pass the cursor unchanged to get the next page; maximum limit is 100. `GET /v1/runs/{id}` returns the saved task plus nullable execution metadata. Older records have no execution metadata. A failed task may have an `outcome_unknown` execution; do not automatically retry it.

Legacy task executions can include `routing_record_version: "routing-record-v1"` in `execution.configuration`, with `routing_decision`, `catalog_snapshot`, and `task_understanding`. The decision records policy version, ranked candidates, exclusions and weighted score components. The snapshot preserves metadata passed to the policy after any provider prefiltering; it does not describe every configured provider. Scores use configured tiers, not measured quality or monetary cost. These optional fields survive provider failure but are absent from older executions, explicit Labs comparisons and tasks that fail before execution admission.

Catalog-aware tasks use `routing-record-v2` and include policy context, facts and saved routing options. The execution response also lists the child attempts, if any. Clients can read the public `GET /v1/routing/catalog`. Signed-in clients can read or update `/v1/routing/settings`, and send a goal and preference to `POST /v1/routing/preview` without making a provider call. `max_attempts` defaults to one. Increasing it permits bounded fallback after definitive configuration or rate-limit failures. An unknown delivery outcome ends the run.

## Labs

`GET /v1/labs/candidates` lists available configured capabilities and supported settings. Create with `POST /v1/labs`:

```json
{
  "goal": "Explain the supplied concept in three steps.",
  "candidates": [
    {"capability_id": "general-fast", "instructions": "Use an everyday analogy."},
    {"capability_id": "general-strong", "instructions": "Use an everyday analogy."}
  ],
  "repetitions": 1,
  "max_output_tokens": 2048
}
```

The 202 response contains a persisted comparison and scheduled execution IDs. The operator must run the dedicated worker. Poll `GET /v1/labs/{id}`; list saved comparisons with `GET /v1/labs` using the same pagination conventions. Creation is not an exactly-once API after completion: inspect saved comparisons after an ambiguous response before creating another.

`POST /v1/labs/{id}/cancel` with `{}` prevents future calls. `GET /v1/labs/{id}/export` returns a downloadable `mohalla-comparison-v1` JSON package. It is a record, not a credential-bearing executable configuration.

`POST /v1/labs/{id}/executions/{execution_id}/assessments` accepts a human rating with notes, a `valid_json` check, or a `required_phrases` check. Only succeeded outputs can be assessed. Assessments are append-only and retain their author and evaluator version.

See the [generated API reference](/developers/reference/) for schemas. Failure statuses, unknown usage and individual repetitions must remain visible in integrations. No endpoint guarantees factual correctness or monetary spending limits.

## Unified History

`GET /v1/history` includes chat sessions, assistant executions, workflow executions, single runs, and Labs comparisons. Filter with `kind`, `status`, `q`, `model`, `workflow_name`, `date_from`, or `date_to`. Use `limit` and `offset` for this endpoint. Each item has a `kind` and may include the associated session or workflow ID. The `detail_url` points to the web app.
