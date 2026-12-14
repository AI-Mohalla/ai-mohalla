# Plan 01 — Adaptive orchestration core

## Intent and status

The product's candidate differentiator is **selecting and coordinating suitable capabilities for a goal, with defensible trade-offs and useful transparency**. The platform must eventually demonstrate better task outcomes or resource use against simpler baselines. Merely calling multiple models, or always choosing the strongest one, does not establish that value.

**Priority clarification — 13 November 2026:** [Plan 02](02-integrated-platform-v0.1.md) defines the immediate integrated prototype track: task workspace and Experiment Labs over shared execution infrastructure. This plan remains the production engineering reference; its release and safety gates are unchanged. Local prototype slices may precede the remaining production scope, but Labs must not bypass shared execution, ownership or applicable spending controls.

The [product context](../../AI_Mohalla_Application_Context.md) remains authoritative. This plan defines the proposed target architecture and incremental delivery. **Step 1 and Step 2A are implemented; Step 2B and later gates remain planned.** The existing service remains a development skeleton; the production gates in this plan are not yet satisfied.

Initial scope is text goals, one selected capability per attempt, and a bounded sequence of attempts when recovery is justified. Start with a modular monolith using the existing FastAPI service and Postgres for shared deployments. Keep SQLite for fast isolated tests. Introduce workers and a queue only with the durable execution slice that requires them; do not split the service into microservices or add an agent framework to implement basic routing.

## Product invariants

1. Users express outcomes and priorities. Clients do not own model selection.
2. Hard requirements eliminate candidates before preferences rank them. A low price never compensates for missing task/input support or a disallowed provider.
3. Unknown estimates stay unknown. A tier score is not a correctness probability, a measured cost, or a delivery guarantee.
4. Every attempt consumes the same run-level budget and deadline, including classifiers, evaluators, retries and fallback. Recovery must be bounded.
5. A run is durably accepted before any paid provider dispatch. A database outage cannot silently permit new paid work without an admission record.
6. Client idempotency prevents duplicate local admission; it does not by itself make a remote model call exactly once.
7. Never promote a routing policy from its own unverified outputs. Offline evaluation, review, shadow comparison and controlled rollout precede promotion.
8. Raw goals and outputs are protected application data. Do not put them or secrets into ordinary logs, metrics labels, provider error strings or public routing explanations.

## Target online pipeline — proposed

```mermaid
flowchart TD
    A[Authenticate and validate request] --> B[Admit run: idempotency, quota, deadline]
    B --> C[Understand task and derive requirements]
    C --> D[Snapshot registry and observed metrics]
    D --> E[Filter eligible capabilities]
    E --> F[Rank candidates with versioned policy]
    F --> G[Persist decision and reserve resources]
    G --> H[Record and dispatch attempt]
    H --> I[Normalize output, usage and typed failure]
    I --> J[Validate required output / optional evaluation]
    J --> K{Accept, recover or stop?}
    K -->|Accept| L[Persist final outcome and settle usage]
    K -->|Recovery allowed| M[Recheck remaining budget, health and requirements]
    M --> F
    K -->|Exhausted, denied or uncertain| N[Persist terminal / attention-required outcome]
    L --> O[Deliver result and public trace]
    N --> O
```

An empty eligible set produces an explicit rejection/failure. Candidate ranking is not permission to execute. Admission, spending checks and dispatch are separate responsibilities. User text is task data, not authority to override platform policies, access restrictions or budgets.

### Responsibilities

| Boundary | Owns | Must not own |
| --- | --- | --- |
| API/admission | Identity, validation, idempotency scope, request limits, quotas | Model scoring or vendor-specific request bodies |
| Task understanding | Task category, input/output requirements, complexity estimate with evidence/source | Authorizing tool access or silently relaxing constraints |
| Registry | Versioned task/modality/context support, configuration references and availability | Credentials in snapshots or model execution |
| Routing policy | Eligibility, normalized scores, ranked choices and explanation | HTTP, database commits, retries or provider calls |
| Execution controller | Durable attempt state, deadline, concurrency, reservations and recovery policy | Changing scoring weights from one anecdotal outcome |
| Provider adapters | Typed request/result/error translation, usage and remote request IDs | Independent hidden retries or public error leakage |
| Evaluation | Required-output validators and optional versioned quality checks | Unbounded repeated judging or claims of guaranteed correctness |
| Persistence/repositories | Transactional transitions, ownership checks, snapshots and ledger | Capability-selection policy |
| Observability | Correlated operational events and bounded metrics | Default prompt/output collection or high-cardinality user labels |

Keep domain contracts independent of FastAPI and SQLAlchemy. Introduce small interfaces when a second implementation or test seam needs one; avoid empty future packages. Use an injected clock and controllable transport for recovery tests, not sleeps or real paid calls.

### Registry and observation pipeline — proposed

Operator-reviewed capability/configuration metadata → schema and compatibility validation → immutable catalog revision → active snapshot → bounded health observations and aggregated attempt measurements → freshness/availability update → reviewed revision or rollback.

Keep configured availability separate from observed health, provider throttling and circuit-breaker state. Distributed workers need a shared, consistent health/concurrency policy rather than independent process-local assumptions. Store measurements with window, sample count and model revision; expire stale observations. Metadata refresh never mutates the snapshot already attached to a run. Do not silently discover, enable or send user data to a new provider without an allowed-provider configuration and review.

### Evidence and policy pipeline — proposed

Authorized outcome/usage observations → privacy/retention filtering → versioned evaluation set and rubric → baseline comparison → reviewed candidate policy → shadow/canary promotion → monitored rollout or rollback.

Operational health updates and policy learning have different authority: a transient outage may exclude a provider under an explicit health rule, but one provider error or one model judge score must not rewrite global ranking weights. The evaluation/release requirements below govern promotion.

## Routing and understanding

### Step 1 baseline — implemented

`route_capabilities()` is a pure policy that produces an immutable `RoutingDecision`. It records the policy version, task type, preference, chosen ID, ranked eligible IDs, and every candidate's eligibility/rejection codes and weighted score components. It does not retain the goal or call providers.

The `tier-routing-v1` eligibility rules are availability and task support. A catalog entry containing `other` retains the existing explicit general-purpose convention; a specialist without the task is excluded. Missing/empty task declarations do not imply support. Future modality/context/provider/access constraints are not implemented by this baseline.

For each eligible candidate, normalize quality as `(quality_tier − 1) / 2`, cost utility as `(3 − cost_tier) / 2`, and latency utility as `(3 − latency_tier) / 2`. Apply the existing preference weights and divide by their sum. Scores lie between 0 and 1 and are **metadata utility scores, not confidence values**. Ties prefer an eligible default, then stable capability ID. Defaults never bypass eligibility. Duplicate IDs are rejected.

The original slice retained `select_capability()` as its compatibility boundary. Plan 03 now calls the same pure routing function directly so admitted task executions save the full decision and input snapshot before dispatch. The run table retains the public explanation. Pre-admission failures and provider prefilter exclusions remain outside this record; complete admission auditing is still future work.

### Step 2A — implemented contracts and runtime boundaries

Runtime is explicit: development/mock is the default, live requires credentials, and production requires live mode, Postgres, HTTPS and a valid provisioned catalog. A provider key alone no longer activates calls. Production startup performs neither table creation nor seeding; an operator applies migrations and explicitly provisions the empty catalog when appropriate.

The pipeline captures an immutable, normalized, digest-validated `catalog-v1` metadata snapshot before selection and attaches its revision to the internal routing decision. Plan 03 additionally persists this snapshot per admitted task execution; a central historical catalog remains future work. Credentials/settings are outside the snapshot; evidence remains declared tiers rather than observed measurements.

Provider results now normalize optional usage and safe response metadata; errors carry categories, delivery state and optional Retry-After. Unknown usage remains unknown, timeouts do not imply safe retry, and no recovery is enabled. The v0.1 slice now stores selected configuration and result metadata in owned execution records; Plan 03 adds full ranked decisions and input snapshots for admitted tasks; central catalog history remains future work. See [implemented contract details](../architecture.md#provider-and-snapshot-contracts).

**Step 2B remains required:** explicit modality/context/operation support, per-provider configuration eligibility before ranking, versioned prices/measurements with freshness/unknown-value policy, and historical catalog persistence coordinated with the durable storage design. Current 2A startup checks do not replace these constraints or production release gates.

### Subsequent policy evolution — proposed

Replace ad hoc task keywords through evaluated stages: retain a deterministic baseline; add a task/requirements classifier only when benchmarked; use a bounded LLM classifier only where justified. Structured classification output must be validated, and its model/prompt/version, latency and cost belong to the run. Unsupported requests should be rejected or explicitly limited, not answered under an invented capability.

Registry hard fields will include input/output types, context limits, supported operations, allowed-provider/data-location policies and usable configuration. General-purpose support should eventually be an explicit field rather than an overloaded `other` task. Migrate old rows deliberately; do not silently reinterpret them.

Scoring then uses task-specific measured quality/reliability and estimated latency/cost, each tagged with sample size, source and freshness. Reject unsafe unknowns for hard constraints; otherwise use an explicit conservative prior and disclose missing measurements. Separate caller requirements from soft preferences. Do not expose a score as a probability without calibration evidence.

## Proposed durable data and lifecycle

Use additive Alembic migrations and repository transaction boundaries, with real Postgres integration tests before release. Remove unconditional startup schema creation from production startup as part of the migration/admission slice; review existing untracked schemas rather than automatically stamping them.

| Record | Required purpose |
| --- | --- |
| Run | Tenant/actor, request fingerprint, state, timestamps, absolute deadline, policy/registry/classifier versions, final outcome and error code |
| Routing decision | Run/decision ID, bounded non-secret capability/measurement snapshot, constraint checks, candidate evaluations, chosen ID and policy version |
| Attempt | Run ID, attempt index, capability/provider/model revision, dispatch/finish timestamps, state, error category, usage and remote request ID |
| Usage reservation / ledger | Estimated/reserved/observed cost separately, currency, price revision, known/unknown usage and reconciliation state |
| Evaluation | Run/attempt ID, validator or evaluator version, rubric/dataset version, result and resource usage |
| Idempotency / outbox | Tenant-scoped request identity and durable execution handoff when workers are introduced |

Proposed run states are `accepted → planning → running → evaluating → succeeded`, with explicit failure, cancellation, deadline and attention-required outcomes. Attempts distinguish `prepared`, `dispatching`, `running`, `succeeded`, `failed` and `outcome_unknown`. Enforce allowed transitions and use conditional updates/leases to prevent two workers finalizing the same attempt.

Do not hold a database transaction open over a provider request. Commit intent before dispatch; commit result afterward. A crash or timeout after dispatch can leave an unknown remote outcome. A lease/fencing token protects local state, not remote exactly-once execution. Reconcile through a provider request ID where supported; otherwise mark uncertainty rather than blindly reissuing paid work.

Give each repository operation/worker unit of work a clearly owned session; do not share a SQLAlchemy session across concurrent attempts or keep using a request-owned session after cancellation. Choose and test the session/driver execution model during this slice, including shutdown and cancellation. The current `to_thread` bridge is not the final lifecycle design for durable workers.

Idempotency is scoped to authenticated tenant + key, backed by a unique constraint and a normalized request fingerprint including constraints. Same key/same request reuses the admitted run; a mismatched fingerprint returns conflict. Define retention and in-flight key rules in the public contract before enabling this feature. Concurrent duplicates must not dispatch twice locally. When using a queue, an outbox avoids committing a run without publishing its job; workers must tolerate repeated delivery.

Keep the existing synchronous `/v1/runs` terminal response until its replacement is designed and documented. An asynchronous mode needs admission/retrieval/cancellation contracts, authorization and UI changes together. Do not silently return new pending states to clients that only understand terminal results. Public traces expose useful selection/execution facts, not provider secrets, internal policy restrictions or hidden model reasoning.

## Recovery, evaluation and spending — proposed

Provider adapters normalize invalid input, authentication/configuration, throttling, transient availability, timeout, malformed/empty output and uncertain delivery into typed categories. The controller owns the one recovery policy; avoid multiplicative adapter/SDK/controller retries. Permanent errors are not retried. Recoverable errors use bounded backoff/jitter and `Retry-After` when applicable, without exceeding the remaining deadline. A timeout may already have caused work or charges; retry safety needs explicit provider semantics. See [AWS guidance on timeouts and retries](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/).

Retrying the same capability and falling back to a different one are different decisions. Every fallback must pass the original constraints again, reserve remaining resources and record its reason. Begin sequentially with a small configured total-attempt limit. Do not introduce speculative fan-out or race paid providers by default. Cancellation stops future dispatch and requests remote cancellation only where supported; it does not imply a refund or prove remote work stopped.

Use decimal monetary values and versioned pricing, not float scores, in cost accounting. Track estimates, reservations and observations separately; missing usage is not zero. Reserve a conservative input/output allowance including evaluator work. Refuse a claimed hard cost ceiling when sufficient pricing/token information is unavailable; no local budget mechanism can promise a provider's final invoice. Limit tokens, body size, attempts, evaluator calls and concurrent work independently.

Output validation starts with deterministic rules relevant to the request (nonempty answer, declared output schema, required fields). Optional quality review gets a separate budget and versioned rubric. A judge's opinion is evidence, not certainty; do not loop until a judge agrees or silently “repair” arbitrary content indefinitely.

## Offline evidence and policy releases — proposed

Maintain a versioned, non-sensitive evaluation set stratified across explain/summarize/code, task difficulty, length and expected format. Keep training/calibration examples separate from held-out evaluation. Use reviewed answers/rubrics and executable correctness checks where applicable; report limitations of model judges.

Compare against always-Fast, always-Strong and the previous policy on the same tasks. Measure task success, quality distribution, observed cost/unknown-cost rate, end-to-end p50/p95 latency, failure/recovery rate, eligibility violations and overhead from routing/evaluation. Report sample counts and uncertainty; no fabricated percentages or unsupported “best model” claims.

Store dataset, registry, model, prompt and policy versions so comparisons can be reproduced. Define release thresholds before running the experiment. Promote a candidate through offline review → shadow decisions without extra user-facing paid work → bounded canary → monitored rollout. Retain the previous policy for rollback. Feedback collection must respect consent, retention and tenant boundaries; do not train or alter live routing weights automatically from raw user goals.

## Delivery sequence and acceptance gates

| Step | Scope | Done when |
| --- | --- | --- |
| 1 — Routing foundation | Pure structured decision, eligibility, normalized scoring, stable ties, compatibility wrapper | Existing preference behavior passes; unsupported/unavailable/default edge cases fail closed; scores explainable; no provider I/O in policy. **Implemented.** |
| 2A — Contract foundation | Request-scoped revisioned snapshots; typed usage/errors; explicit runtime mode; offline production config/catalog checks | **Implemented.** Missing live credentials fail closed; production never substitutes mock or creates/seeds tables; metadata remains in-memory until durable storage. |
| 2B — Registry enrichment | Context/modality/operation requirements; provider config eligibility; versioned prices/measurements and freshness rules | Hard constraints filter before ranking; stale/unknown evidence handled explicitly; storage/version migration design reviewed. **Planned.** |
| 3 — Durable admission and tenancy | Authentication/ownership, run/decision/attempt migrations, repository boundaries, idempotency and safe startup | Auth/tenant isolation and concurrent duplicate tests on Postgres; paid dispatch requires committed admission; crash/unknown-outcome cases covered; current sync API preserved. |
| 4 — Bounded execution and second provider | Deadline/reservation controller, concurrency limits, normalized recovery and one real additional adapter | Scripted timeouts/429/5xx/permanent errors cannot create unbounded attempts or spending; fallback respects original constraints; live staging smoke test for both adapters. |
| 5 — Evaluation and evidence | Deterministic validators, bounded optional review, versioned dataset and baseline comparisons | Policy improvements supported by recorded quality/cost/latency evidence; evaluator cost included; no silent change to active policy. |
| 6 — Production release | Deployment, CI, migration/rollback, readiness, observability, retention and controlled policy rollout | Release checklist below passes in staging; documented rollback and on-call recovery drills. |
| 7 — Workflows/tools | Explicit step graph, typed inputs/outputs, permissioned tools and compensation boundaries | Single-step production gates stable first; bounded DAG execution, tool authorization and side-effect tests before release. |

Each step is a reviewable implementation slice, not a scaffold of empty modules. Split a large step into small PRs while preserving its admission/security gates. The next production engineering slice is Step 2B, followed by durable storage/admission before enabling recovery; immediate prototype work follows Plan 02. No production release is implied by 2A's stricter runtime configuration.

## Production release checklist — required, not implemented yet

- Protected identity and tenant ownership on every run, attempt, retrieval and idempotency operation; rate/concurrency limits and spend controls for paid requests.
- Migrations tested from supported previous schemas on Postgres, backup/restore verification, safe roll-forward or reviewed rollback, and no automatic production `create_all()`.
- Graceful shutdown, bounded connection pools/HTTP clients, absolute deadline propagation, overload rejection and recovery tests with an injected clock.
- Liveness separated from database/config readiness; a provider outage reflected through health policy without making every probe a paid model request.
- Correlated run/decision/attempt/request IDs, error category and duration/usage metrics. Keep payload collection off by default. Prompt/output telemetry can contain sensitive data; apply explicit collection/retention rules and select a supported telemetry-convention version. See [OpenTelemetry's GenAI content guidance](https://opentelemetry.io/docs/specs/semconv/registry/attributes/gen-ai/).
- CI: isolated unit tests, real Postgres migrations/concurrency tests, provider contract tests, API-reference drift, public-doc links/build, dependency checks, and a credential-protected opt-in staging smoke suite.
- Fault tests for crash before dispatch, ambiguous dispatch, provider success followed by save failure, worker restart, duplicate requests, cancellation and exhausted budget/deadline.
- Public error/timeout/idempotency/recovery docs describe actual guarantees. Contributor guides record architecture decisions and operational runbooks. No untested reliability or monetary guarantees in product copy.
