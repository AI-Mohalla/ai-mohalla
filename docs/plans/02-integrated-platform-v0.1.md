# Plan 02 — Integrated platform prototype v0.1

**Decision date:** 13 November 2026  
**Status:** Local v0.1 implemented and tested in mock mode (14 November 2026). The task workspace, owned history, shared single-attempt records, Anthropic adapter, database worker and saved Labs comparison/assessment/export flows are implemented. Live two-provider smoke runs, Postgres contention verification and independent-user acceptance are outstanding. The steps below preserve the delivery rationale; implemented code is not production certification.
**Immediate goal:** Build a usable integrated prototype with a task workspace and Experiment Labs sharing one execution foundation.

## 1. Direction and decision rationale

AI Mohalla remains an integrated AI capability platform. Experimentation is a major feature alongside normal task execution, not the prerequisite for building a usable product.

> Users request outcomes. Developers integrate capabilities. Researchers explicitly compare approaches. These experiences share execution infrastructure and expose controls appropriate to each audience.

The earlier version of this plan prioritised a local research experiment before the platform experience. The clarified decision prioritises a **working product skeleton**: a few complete flows with real execution and persisted results. Its useful experimental protocol is retained in the deferred research appendix. Quotation comparison is not a prerequisite, product niche commitment or the only supported user task.

The long-term audiences remain end users, developers and AI systems researchers. Initially, the builder can exercise all three roles; the prototype does not require a researcher community or a commercial launch.

Evidence-informed execution remains a candidate differentiator, not a demonstrated advantage. This prototype establishes a coherent product and a place to investigate that candidate. Provider counts, comparison screens and multiple audiences do not establish superiority over existing platforms.

## 2. Scope of v0.1

| Area | Working prototype scope | Deferred |
| --- | --- | --- |
| Accounts | Existing signup/login and ownership of new task/Labs records | Organisations, elaborate roles, public developer key service |
| Task workspace | Text goal and preferences → result or clear failure → execution details | General autonomous workflows and dynamic task decomposition |
| History | List and reopen owned tasks, including failed runs | Semantic search, memory and shared knowledge workspaces |
| Capability foundation | Small configured catalogue, consistent adapters, two independent real providers plus mock mode | Large marketplace, automatic provider discovery, broad multimodality |
| Experiment Labs | One supplied text task compared across selected model/prompt configurations; bounded repetitions; saved comparison and export | Large dataset jobs, public leaderboards, learned selection and automatic research conclusions |
| Usage and limits | Actual reported usage where available, unknown values labelled, bounded calls/output/concurrency/time | Bundled subscriptions, payment processing and invoice guarantees |
| Evaluation | Human assessments and task-relevant deterministic checks with provenance | Universal quality score or correctness guarantees |

A model is not a provider, and a capability may later include a tool or workflow. For v0.1, prove the provider boundary with a small number of configurations rather than filling a catalogue with near-identical entries.

The initial completion target is a local or controlled prototype. Public/shared paid operation requires the applicable production gates in [Plan 01](01-orchestration-core.md). A polished UI does not imply production readiness.

## 3. Two complete user flows

### Task workspace

1. Sign in and submit a text goal with a supported preference.
2. Backend orchestration selects an eligible configured capability.
3. Receive a result or explicit failure, with model/provider identity, meaningful selection details, timing and known/unknown usage.
4. Find the task in history and reopen the same stored result after reload or a new session.
5. Start a new task without being asked to configure an experiment or choose a model.

Preserve “users ask for outcomes, not models.” A configured tier score must remain labelled as configured policy metadata, not measured quality or confidence.

### Experiment Labs

1. Sign in, enter one permitted text task and choose a small set of explicit configurations.
2. Select model/capability, supported prompt settings and a bounded repeat count. Show the actual configurations; do not pretend unsupported settings are equivalent across adapters.
3. Review the number of planned calls and applicable limits. Start the comparison explicitly.
4. Inspect each output, failure, timing and reported usage. A failed candidate must not hide successful ones or disappear from the comparison.
5. Add a human assessment or run a suitable deterministic check. Keep these separate from raw outputs and execution status.
6. Reopen the saved comparison and export its configurations, results, limitations and evaluation provenance.

Researchers deliberately select experimental variables; this does not move ordinary task routing into the frontend. The backend validates all Labs selections against availability, access and provider restrictions. No silent model substitution or fallback is allowed in a comparison intended to evaluate a selected configuration.

## 4. Current foundation and next architectural boundary

At the time this plan was approved, code provided authentication, a task form, deterministic routing, registry snapshots, mock/OpenAI-compatible adapters and persistence of results. [The pipeline](../../apps/api/app/orchestration/pipeline.py) then executed once and saved the run afterward; [evaluation](../../apps/api/app/orchestration/evaluate.py) is pass-through. The original [API router](../../apps/api/app/api/router.py) had task submission but no history retrieval endpoint. Usage/error metadata were not yet durable. The current implementation status below supersedes this baseline.

Build on this code rather than restarting. Introduce a shared execution service as concrete requirements emerge:

| Boundary | Owns |
| --- | --- |
| Task API/orchestration | User goal, preferences, eligibility and selection policy |
| Labs API/controller | Explicit comparison configuration, candidate validation, repeat scheduling and comparison state |
| Shared execution service | Persisted execution/attempt lifecycle, limits, adapter invocation, usage and failures |
| Provider adapters | Service-specific translation, reported identity/usage and typed errors; no independent hidden retries |
| Persistence | Ownership, snapshots, attempts, outputs and evaluation records |
| Evaluation | Human annotations and versioned deterministic checks; not an unbounded execution loop |

Task and Labs entry points should invoke the same execution component. Avoid implementing a second provider-calling engine in the browser or Labs controller. Keep the existing task request contract stable; add explicit Labs contracts rather than overloading `goal/preference` with experimental configuration.

Suggested record structure: an owned task execution or experiment references executions; each execution has configuration snapshots, attempts and optional evaluation records. Capture requested and provider-reported model identity separately. Older runs with incomplete metadata remain readable with unknown fields rather than invented values.

Persist dispatch intent before new paid execution. On restart, uncertain remote outcomes stay uncertain and are not automatically retried. A local database record does not guarantee exactly-once remote work or billing.

## 5. Step-by-step delivery

### Step 1 — Specify flows and contracts

**Build:** map the two flows above to UI states and API/data contracts. Specify success, failure, partial comparison, reload and interrupted execution states. Define ownership and metadata visibility. Keep mock/live mode explicit.

**Deliverable:** reviewed request/response and record sketches, plus a short screen/state outline. No disconnected placeholder pages or empty future modules.

**Done when:** every visible state has a defined stored representation or response; task users and Labs users have distinct controls; the next backend migration is concrete.

### Step 2 — Complete the shared execution records

**Build:** additive migrations and a small execution service that stores the selected configuration, dispatch intent, result/failure, timing and available usage. Persist enough immutable metadata to explain what actually ran. Add limits for input, output, total calls, concurrency and deadline, initially with sequential execution and automatic retries disabled.

**Deliverable:** existing task submission runs through the shared service and produces inspectable records in mock and opt-in live mode.

**Done when:** tests cover ordinary success, provider failure, malformed usage, interrupted/uncertain attempts and persistence failure. No paid dispatch occurs after admission persistence fails. Secrets never appear in public records or exports. A restart does not silently repeat uncertain work.

Keep measured cost, estimated cost and relative cost tiers distinct. Unknown usage is not zero. Request/token limits bound execution but do not promise an exact invoice. Use configured conservative limits and known pricing where monetary estimates are shown; defer billing guarantees.

### Step 3 — Finish task history and workspace

**Build:** owned list/detail retrieval with bounded pagination, then the history and detail UI. Reopen completed/failed tasks and display stored execution information. Preserve readable legacy records. Users must not gain access to another account's task through IDs or listing filters.

**Deliverable:** an independently usable submit → result → history → reopen flow.

**Done when:** API ownership and pagination tests pass, the frontend builds, and browser checks demonstrate reload/new-session reopening, failure display and clear mock labels. Update the generated API reference and affected public guides with actual behaviour.

### Step 4 — Prove multi-provider integration

**Build:** one additional independent real provider integration, with a deliberately small set of model configurations. Select the provider based on available credentials, supported operations and a meaningful adapter-contract difference. Validate configuration and eligibility before dispatch; retain mock-only default testing.

**Deliverable:** both provider paths produce consistent stored result/error/usage records through the shared service.

**Done when:** contract tests cover both adapters, provider restrictions apply to all requests, and explicitly configured live smoke tests exercise each provider. Missing credentials must remain a clear setup limitation, not hidden mock substitution. Real access is necessary to claim live integration is complete, but not to implement or test the adapter locally.

Do not add automatic fallback in this slice. Two independent candidates are sufficient for the first useful Labs comparison.

### Step 5 — Deliver Experiment Labs v1

**Build:** the comparison configuration screen, backend controller, saved per-candidate executions and side-by-side results. Begin with one task, a small bounded number of configurations, sequential runs and a bounded repeat count. Show partial success, unknown usage and evaluation provenance. Export a versioned JSON package; a table/CSV summary may accompany it.

**Deliverable:** configure → explicitly start → compare → annotate/check → reopen → export.

**Done when:** the export identifies task/configuration, prompts and supported settings, model/provider identity, timestamps, execution failures and evaluator versions. A comparison can be repeated from the export with appropriate credentials without promising identical hosted-model output. Tests cover owner isolation, request limits, repeat scheduling and mixed success/failure.

Choose execution lifecycle deliberately: either impose a small synchronous comparison limit or add explicit persisted job status and retrieval. Do not launch untracked background work that outlives the request. Stop/cancel must prevent future dispatch; never imply it reverses already dispatched provider work or charges.

Private task history is not automatically sent to Labs. Any “compare this task” action must be explicit, preserve ownership and show the additional executions being requested.

### Step 6 — Validate the integrated prototype

**Build/use:** complete a small manual acceptance set with both normal users and people trying Labs. Ask someone outside the builder to submit/reopen a task and independently configure/export a comparison. Record confusion, setup effort, failures and missing information.

**Deliverable:** a concise v0.1 acceptance record and prioritised fixes, with actual limitations documented.

**Done when:** both flows work without the builder narrating each step, the shared backend is used by both, and reported features match implementation. Quality advantage, research novelty and willingness to pay remain separate questions.

The first research study can then use the retained appendix, or another well-defined task family. A study should inform the next orchestration investment rather than delay the basic platform indefinitely.

## Current implementation and remaining gates

- Steps 1–3: workspace routes and state mapping, additive migration 0003, admission-before-dispatch, optional task idempotency, owner-scoped history and stored result details are implemented.
- Step 4: Anthropic Messages translation and explicit catalog provisioning are implemented with mocked contract coverage. Live validation requires configured access and an explicit spending limit.
- Step 5: 2–3 configurations × 1–3 repetitions, a dedicated sequential worker, leases/heartbeats, cancellation, partial results, human assessments, JSON/phrase checks and versioned JSON exports are implemented.
- Step 6: 145 backend tests passed, including ownership, migration and interrupted execution coverage. The web build, generated API reference, docs checks and link validation passed. Browser checks covered task submission and reopening, saved comparisons and assessments, light and dark appearance, mobile candidate tabs and drawer focus restoration. Independent users have not yet completed the acceptance exercises. Postgres multi-process verification remains required before shared deployment.
- Defaults: 2,048 output tokens (maximum 4,096), 60-second maximum calls, ten-minute comparison deadline including queue time; no retries/fallback. One active task and one active comparison per account. Run one worker for the prototype.
- Deliberate limits: no pricing estimates, universal quality scores, streaming or public developer keys. Comparison creation is not idempotent after completion; ambiguous responses direct users to saved comparisons before another submission.

## 6. Prototype completion checklist

- [x] Existing account flow works and all new task/Labs records have enforced ownership.
- [x] A user can submit a text task, see a real or explicitly labelled mock result, and reopen it later.
- [x] Failed and interrupted work is represented honestly; unknown usage is visible.
- [ ] Two real provider integrations work through shared contracts, verified with opt-in live smoke runs.
- [x] A researcher can compare selected configurations, inspect partial results and export the saved comparison.
- [x] Human assessments and deterministic checks are distinguished from factual correctness claims.
- [x] Configurations, limits and execution records are persisted; secrets are excluded.
- [x] Backend tests, relevant migrations, frontend build/browser checks and API/doc contract checks pass for implemented slices.
- [ ] No feature requires hidden founder intervention to complete its advertised prototype flow.
- [x] Prototype limitations and remaining production gates are documented.

## 7. Release discipline and documentation

[Plan 01](01-orchestration-core.md) remains authoritative for production admission, tenancy, recovery, spending and release requirements. This plan selects a narrow prototype sequence from those foundations; it does not require implementing every production subsystem before local development. Shared paid use still requires applicable limits and isolation. Asynchronous workers, recovery and external side effects must meet their own lifecycle gates before they are enabled.

Use SQLite and mock fixtures for fast local development. Test supported migration paths and real Postgres ownership/concurrency behaviour before shared deployment. Keep paid calls outside default tests and CI. Run only checks relevant to each implementation slice, then update contributor and public API documentation when actual behaviour changes.

Maintain one source of truth for plan status here and a short summary in the roadmap. Keep raw experiment output in a configured ignored directory; retain only curated evidence and decisions in `docs/research/`. Do not create public documentation claiming Labs exists before it is implemented.

## 8. What follows v0.1

Prioritise observed needs rather than catalogue size:

1. Add dataset/batch experiments, richer rubrics and reproducible packages when single-task Labs exposes the need.
2. Establish direct-model and simple-routing baselines before evaluating fixed workflows.
3. Compare decomposition with one model against the same workflow with heterogeneous assignments before adding automatic planning.
4. Promote useful strategies through explicit reviewed versions; never silently train or change live routing from private user conversations.
5. Add provider breadth, modalities or developer access features for concrete tasks or integration needs.
6. Consider subscriptions after defining what is sold, measuring costs and operating reliable usage/accounting controls. Billing is not a v0.1 dependency.

Research participants initially bring their own permitted material. Operational records are private by default. A future shared dataset needs a defined purpose, explicit contribution, retention/deletion rules, permissions and access controls; removing names alone is insufficient. Subjective feedback, model judgments and independently verified correctness remain distinct evidence.

Deferred: public model marketplaces and leaderboards, bundled subscriptions, general autonomous agents, broad OCR/multimodality, automated provider discovery, custom router training and live business-system actions.

## 9. Immediate implementation starting point

The first slice is **Step 1 followed by the smallest useful part of Step 2**: specify the execution/attempt metadata and add durable records to the existing task flow. Then expose owned history in Step 3. Do not start with billing, a large provider list or a standalone research CLI that bypasses the product's execution service.

The immediate milestone is a complete task workspace with reliable records. The v0.1 milestone adds a second provider and a working Labs comparison using those same records and execution contracts.

## Appendix — Deferred controlled orchestration study

**Status:** Preserved research proposal for use after the basic platform/Labs loop works. This appendix does not prescribe the initial product build sequence or constrain normal tasks to quotation comparison. A dedicated related-work review is required before claiming academic novelty.


### Research question

**When does decomposing a task improve its outcome, and does assigning different capabilities add benefit beyond decomposition with one model?**

Use supplier-quotation comparison as the provisional task family. This is an evaluation fixture, not a market decision. It combines document extraction, dependent calculations, missing-information detection and a final recommendation, with independently checkable components.

Start with supplied plain text or Markdown quotations. Exclude OCR, web research, scanned PDFs, live purchasing and external business-system writes. Use synthetic or explicitly permitted material. Keep currency conversions and tax assumptions supplied in the task rather than relying on current external facts.

Example task:

> Compare three quotations using the supplied quantities, delivery charges and discount rules. Identify missing terms. Recommend an eligible option under the stated budget and explain the result using the supplied evidence.

Include clean and ambiguous cases: missing delivery costs, conflicting quantities, conditional discounts, different units, unavailable options, and cases with no justified recommendation. Missing information must remain missing.

### Strategies to compare

| ID | Strategy | Experimental purpose |
| --- | --- | --- |
| S0 | Deterministic/template baseline on cases where it applies | Establish whether an LLM is needed at all; report its narrower coverage |
| S1 | Fixed stronger candidate handles the whole task | Practical quality baseline; “stronger” is provisional until measured |
| S2 | Fixed lower-cost candidate handles the whole task | Cost baseline |
| S3 | Simple versioned rule chooses one model for the whole task | Separate selection from decomposition |
| S4 | Fixed decomposed workflow uses one model throughout | Isolate the effect of decomposition and multiple calls |
| S5 | The same fixed workflow assigns different models to stages | Isolate the additional effect of heterogeneous assignment |

For S4/S5, begin with extraction → deterministic calculation → recommendation. Start with manually defined stage assignments. Learn or dynamically generate assignments only after these baselines are understood.

The primary comparisons are **S4 versus S1** and **S5 versus S4**. Include S3 as a practical selection baseline. Different model calls need not mean different providers, and a fixed workflow need not involve autonomous agents.

Keep tool access explicit and comparable. If only workflow strategies receive a calculator, a gain cannot be attributed solely to decomposition. Either allow the direct strategy equivalent calculation access or report a separate tool-access comparison. Also compare a single-model multi-call strategy under a comparable budget so extra computation is not mistaken for a benefit of model diversity.

### Dataset and evaluation protocol

Proposed initial scale, adjustable before freezing the experiment:

- Create 12 development cases first, with reviewed expected outputs.
- After the smoke experiment, expand to roughly 60 cases: 20 development, 20 validation, 20 held-out test cases.
- Split by scenario/template family, not merely by changing names or numbers in the same template. Keep related variants together.
- Use development cases to build prompts and workflows. Use validation cases to choose configurations. Keep test cases out of selection and tuning.
- Freeze dataset, prompts, models, workflow and evaluator versions before the final comparison. If test results motivate changes, the old test set becomes exploratory and a new holdout is required for a fresh confirmatory claim.
- Repeat each paid model strategy three times where budget permits. Repetitions measure variability; they do not turn 20 distinct test tasks into 60 independent tasks.

The starting scale is a pilot, not a claim of adequate statistical power for small improvements. Increase distinct task coverage when the results are uncertain. Record timestamps and provider-reported model identifiers because a named hosted model may change; reproducibility means a documented repeatable procedure, not guaranteed identical text.

Primary checks:

| Measure | How to judge it |
| --- | --- |
| Required-field extraction | Compare with independently reviewed source annotations; distinguish absent from incorrect |
| Numerical correctness | Compare totals and conditions with reference calculations; define rounding/tolerances in advance |
| Constraint satisfaction | Check budget, quantity and delivery conditions against the task |
| Recommendation validity | Verify eligibility, reasoning and handling of missing information; allow multiple defensible answers |
| Unsupported claims | Check claims against supplied evidence using a blinded human rubric where practical |
| Cost and latency | Include planning, all stage calls, synthesis, retries and evaluation; report execution and evaluation costs separately as well as combined |
| Failures | Include failed, invalid and timed-out runs in completion-rate denominators; show unknown usage/cost separately |

Schema validity is a prerequisite, not correctness. Model agreement and judge confidence are not ground truth. Start with deterministic checks plus human review of recommendation quality. If a model judge is added later, evaluate its agreement with independent reviewers and account for its cost.

Predeclare the primary endpoint as **the fraction of tasks meeting all mandatory task requirements**, and report component metrics so one composite number cannot conceal an error class. Pair comparisons by task and report uncertainty at the task level. Avoid interpreting tail-latency estimates from a tiny sample as stable service guarantees.

