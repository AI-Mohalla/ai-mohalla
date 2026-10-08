# Module boundaries

Each backend folder is a module with a small public interface. HTTP handlers must not import provider SDKs. The web app must not import orchestration.

## Allowed direction

```text
api  →  orchestration  →  registry
                       →  providers
                       →  domain

orchestration  →  persistence   (save Run / Trace)

api  →  persistence             (read if needed; prefer orchestration)

observability  ←  api, orchestration, providers   (cross-cutting)

auth  →  api                    (later; unused in skeleton)
```

## Rules

| Module | May | Must not |
| --- | --- | --- |
| `domain` | Types and pure helpers | I/O, FastAPI, SDKs, SQL |
| `registry` | Load/seed capabilities | Call LLMs |
| `providers` | Talk to one vendor behind a protocol | Know HTTP routes or UI |
| `orchestration` | Understand, select, execute, evaluate | FastAPI routers; vendor-specific APIs (use adapters) |
| `api` | HTTP, validation, status codes | Provider SDKs; selection scoring |
| `persistence` | DB models, sessions, migrations | Orchestration policy |
| `observability` | Request IDs, timings, placeholders | Business decisions |
| `auth` | Identity later | Block skeleton; keep empty or comments only |
| `apps/web` | Call `/v1/runs` and render trace | Route models or store provider keys for orchestration |

## Adding a capability

1. Register metadata (purpose, task types, cost/latency/quality tiers, provider key).
2. Ensure a provider adapter exists for that key.
3. Do not change `POST /v1/runs` or the UI contract.

## Adding a provider

1. Implement the provider protocol in `providers`.
2. Wire it in the adapter factory.
3. Point one or more registry rows at the new provider key.
