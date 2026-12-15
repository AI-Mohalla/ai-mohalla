---
title: "Discover capabilities"
description: "Read available capability metadata without hardcoding model choices."
---

Use `GET /v1/capabilities` to inspect the catalog available on an instance.

```bash
curl --fail-with-body http://127.0.0.1:8000/v1/capabilities
```

Each entry includes its ID, name, purpose, supported tasks, quality/cost/latency tiers, and availability. Provider keys and concrete model IDs are not exposed by this listing.

## Discover, then submit goals

Use the catalog to explain the instance’s capabilities or show availability. The run endpoint accepts a goal and a preference; it does not accept a capability or model ID to force execution.

Unavailable entries may still appear in the listing. The router excludes them and candidates without task support. The `other` task declaration currently means general-purpose support. If none are eligible, the submission returns a failed run with no selected-capability trace. A default capability cannot override these eligibility checks.

## Built-in entries

| Capability | ID | Quality tier | Cost tier | Latency tier |
| --- | --- | --- | --- | --- |
| Mohalla Fast | `general-fast` | 1 | 1 | 1 |
| Mohalla Strong | `general-strong` | 3 | 3 | 3 |

Both entries support the current explain, summarize, code, and other task categories. Instance operators can change the catalog, so integrations should not rely on those names or tiers forever. The endpoint response remains the source for the instance’s current catalog.

Tier values represent configured characteristics, not measured benchmarks or pricing. See [preferences](/using/preferences/) and the schema in the [API reference](/developers/reference/).

## Chat and workflow models

Use authenticated `GET /v1/models` for the account's model registry. This lists model IDs, supported tasks, modalities, plan tier, availability, and credential source. A listed model may still be ineligible for a particular request. Use model registry IDs for explicit workflow model choices. For Labs, discover selectable capability IDs through `GET /v1/labs/candidates`.
