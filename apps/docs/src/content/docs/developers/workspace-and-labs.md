---
title: "History & Labs API"
description: "Retrieve owned tasks and operate saved bounded comparisons."
---

These endpoints use the same session cookie as task submission. There is no public developer API-key service. All writes require JSON and respect the origin checks. Owned reads return `Cache-Control: no-store`; another user's IDs return 404.

## Tasks

`POST /v1/runs` still accepts `goal` and `preference`. Send an optional `Idempotency-Key` header (1–128 characters) to identify one task. Reusing it with the same normalized task returns the saved result, or 409 with the admitted run ID while it is running. Reusing it with different content returns 409. Keys are retained with the task. One task may run per account at a time.

`GET /v1/runs?limit=20` returns `items` and `next_cursor`. Pass the cursor unchanged to get the next page; maximum limit is 100. `GET /v1/runs/{id}` returns the saved task plus nullable execution metadata. Older records have no execution metadata. A failed task may have an `outcome_unknown` execution; do not automatically retry it.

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
