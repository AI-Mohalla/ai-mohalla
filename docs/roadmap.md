# Scope and roadmap

## Implemented in the current checkout

| Area | Scope |
| --- | --- |
| Accounts and workspace | Email/password sessions and owned Chat, workflow, task, and Labs records. History aggregates multiple execution types. |
| Chat Mode | Classified, preference-aware selection from the model registry, sequential decomposition when applicable, SSE, and saved traces. |
| Single Runs API | Capability routing, deterministic legacy baseline, catalog-aware policy, account routing settings, optional idempotency, and bounded fallback. |
| Developer Mode | Visual graph editor, validation, versioned execution, branching, loop bounds, approval checkpoints, selected tools and utilities, and execution monitoring. |
| Templates | Seven seeded system graphs, import into editable workflows, and private templates. |
| Experiment Labs | Worker-backed explicit comparisons, per-call results, assessments, and export. |
| Inference | Mock and server adapters, account connections for OpenAI, Anthropic, Gemini, and Groq, and models hosted by a reachable Ollama daemon for Chat and workflows. |
| Billing | Plans, usage accounting, credit reservations and settlement, sandbox checkout, and a live Razorpay integration path. |
| Documentation | Standalone searchable public guides and generated reference, with contributor onboarding and architecture in the repository. |

Implementation details and runtime boundaries are in [architecture](architecture.md). Hosted behavior depends on the instance configuration and validation.

## Current engineering priority

[Plan 03](plans/03-measurable-routing.md) preserves the explanation and evidence behind route decisions and defines the held-out study. Versioned records, the catalog-aware policy, and bounded fallback are implemented. Complete dataset and grader validation, calibrate on development data, then compare frozen policies and baselines on a held-out split. Report coverage and uncertainty with the results.

## Open areas

| Area | Work remaining |
| --- | --- |
| Live validation | Verify intended providers and live Razorpay checkout and webhook flows in a controlled deployment. |
| Shared deployment | Verify Postgres contention and recovery, deploy edge rate limiting, and complete isolation and external security review before shared paid hosting. |
| Durable scheduling | Move workflow background execution to durable admission, dispatch, and recovery. |
| Identity and developer access | Account verification and recovery, OAuth/MFA, and client API keys. |
| Evaluation and usability | Held-out routing results, independent-user acceptance, catalog freshness, and deeper controlled Labs studies. |
| Public documentation | Publish the static site at its canonical URL and keep guides and the schema up to date together. |

The [initial slice](plans/00-skeleton.md), [orchestration plan](plans/01-orchestration-core.md), and [integrated prototype plan](plans/02-integrated-platform-v0.1.md) preserve prior scope and engineering rationale. The [application context](../AI_Mohalla_Application_Context.md) records the longer-term product direction.
