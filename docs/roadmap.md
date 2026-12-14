# Scope and roadmap

## Implemented

A user submits a goal and a quality/speed/cost/balanced preference. Heuristic routing selects one capability from the registry, executes through a mock or OpenAI-compatible adapter, and saves the result with an explanatory trace. The web UI provides starter prompts, readable results and run details. Evaluation is a pass-through stub.

An independent product documentation site in `apps/docs` covers regular users and API developers, with search, guides and a generated API reference. Contributor guides stay in `docs/`. The documentation site is not yet hosted.

Routing Step 1 filters task-incompatible/unavailable candidates and produces versioned deterministic decisions. Contract Step 2A adds immutable request-scoped catalog snapshots, typed provider metadata and explicit mock/live runtime modes with production startup guards. The existing HTTP contract is preserved; new admitted task executions retain full decisions and input snapshots; a central catalog history remains future work; v0.1 persists selected configurations and usage/error metadata.

Email/password signup, sign-in, revocable cookie sessions, guarded goal submission and ownership of new runs are implemented. Email verification/recovery, OAuth/MFA remain planned. Owned task history is implemented.

Phase 2 product foundation is implemented: updated workspace navigation separating Chat Mode (`/app`) and Developer Mode (`/app/workflows` with `@xyflow/react`), Templates/Billing/Settings routes, `0005` database foundation (`subscription_plans`, `user_subscriptions`, `credit_balances`, `usage_records`), and `/v1/plans`, `/v1/usage/summary`, and `/v1/runtime/status` endpoints with `PAYMENT_MODE=sandbox` default.

Phase 3 Chat Mode & Intelligent Model Routing is implemented: multi-signal task classification across 8 categories and 3 complexity tiers, centralized `model_registry` with OpenAI-compatible, Anthropic, and Google Gemini adapters, preference-aware `route_models()` scoring with automatic fallback, multi-step decomposition with upstream output passing, persistent `/v1/chat/sessions` multi-turn workspace, and inspectable routing/step traces.

Phase 4 Developer Mode Visual Workflow Builder & Multi-Agent Execution Engine is implemented: `@xyflow/react` full-screen editor with draggable nodes, configuration inspector, undo/redo, versioning, `0007` workflow persistence, safe graph validator, sequential/conditional/loop/approval/tool execution engine, SSE live visualization, idempotent node credit accounting, and the executable Marriage Portal demonstration workflow.

Phase 5 Subscriptions, Credits, Payments & Billing is implemented: `0008` immutable credit ledger and payment/webhook tables, unified credit reservation/settlement/refund across Chat Mode and Developer Mode, backend-enforced `free`/`pro`/`team` plan limits and monthly resets, configurable credit packs, `RazorpayGateway` + `SandboxPaymentGateway` with HMAC verification and idempotent webhooks, pre-execution cost estimation, and the `/app/billing` analytics/checkout dashboard.

Phase 6 Workflow Templates & Unified Execution History is implemented: `0009` `workflow_templates` catalog with all 7 executable pipelines (AI Research, Software Development, Code Review, Content Creation, Document Analysis, Data Analysis, Marriage Portal), `/app/templates/[slug]` visual graph previews, private save-as-template, `/app/history` unified filtered search across all execution types, and dedicated Chat/Workflow execution inspection with versioned graph snapshots and re-runs.

Phase 7 Hardening, E2E Testing & Production Readiness is implemented: end-to-end integration tests across Scenarios A–E, 20-node workflow stress & concurrency tests, SSRF/injection/exception-sanitization security tests, Chat Mode pre-execution plan preview & modal/studio accessibility polish, N+1 batching in `/v1/history`, Free downgrade credit capping, and `seed --all` production provisioning. Live provider smoke runs (`PROVIDER_MODE=live`) and live Razorpay webhook E2E checks (`PAYMENT_MODE=live`) remain release gates requiring external API credentials.

## Feature readiness matrix

| Capability | Status | Notes |
| --- | --- | --- |
| Auth, scrypt hashing, CSRF/Origin checks & user isolation | Implemented & tested | Password reset, email verification, OAuth, and MFA remain future work |
| Chat Mode intelligent routing, fallback & multi-step execution | Implemented (mock default; live adapters ready) | Requires `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `GEMINI_API_KEY` + `PROVIDER_MODE=live` for real inference |
| Developer Mode visual `@xyflow/react` editor & backend engine | Implemented & tested | Single-process asyncio background execution; distributed queue scheduling is future work |
| Seven executable templates (incl. Marriage Portal loop) | Implemented & tested | Produces Markdown/JSON artifacts in mock or live mode; does not deploy external repos |
| Subscriptions, credit ledger, plans, packs & Razorpay webhooks | Implemented (sandbox default; live webhook verified) | Live charges require `PAYMENT_MODE=live` and Razorpay secrets |
| Unified History (`/app/history`) & pre-execution estimates | Implemented & tested | Aggregates Chat, Workflows, Single Runs, and Labs |
| Multi-worker distributed rate limiter / async worker queue for workflows | Not implemented | Uses single-process rate limiter & in-process asyncio background tasks |

## Immediate priority — measurable routing for the major project

[Plan 03](plans/03-measurable-routing.md) extends the existing platform with reproducible routing evidence, sourced catalog facts and held-out policy evaluation. The backend records routing decisions, preserves a legacy baseline and supports catalog-aware scoring, account restrictions and bounded fallback. A held-out study and measured improvements remain open.

## Existing foundation — integrated platform prototype v0.1

Follow [Plan 02 — Integrated platform prototype v0.1](plans/02-integrated-platform-v0.1.md): define task/Labs flows → shared execution records and limits → task workspace/history → a second provider → saved Experiment Labs comparisons → independent usability checks. The local workspace/history, shared execution records, second adapter and worker-backed Labs flows are implemented; live-provider, Postgres concurrency and independent-user validation remain pending.

The prototype serves normal task execution and explicit experimentation through one backend foundation. The first milestone is a complete task workspace with trustworthy records; v0.1 adds a working Labs comparison flow. The long-term audiences are end users, developers and AI systems researchers. Evidence-informed execution remains a candidate differentiator to test.

Controlled decomposition studies follow the basic prototype. The quotation-comparison protocol is retained as a deferred research proposal, not a product niche or a prerequisite to building the platform. Billing, a large provider catalogue and autonomous workflows remain outside v0.1.

## Production engineering sequence

Follow [Plan 01 — Orchestration core](plans/01-orchestration-core.md): routing foundation and contract/runtime foundation (1 and 2A implemented) → registry enrichment (2B) → durable admission and tenancy → bounded execution with a second provider → evaluation evidence → production release gates → permissioned workflows/tools. Each step has its own acceptance criteria; implementing one does not imply the later guarantees exist.

Local prototype development can proceed before all production slices are complete. Plan 02 reuses the relevant execution and ownership foundations; it does not authorize shared paid hosting, automatic recovery or public workflow execution without the applicable Plan 01 gates.

## Future work

These are planning areas, not implemented features or release commitments.

| Area | Intended outcome |
| --- | --- |
| Identity and access | Email verification/recovery, OAuth/MFA, run history and developer API keys |
| Additional providers and fallback | A second provider and explicit recovery behavior |
| Experiment Labs | Saved bounded comparisons and exports in v0.1; datasets and controlled workflow studies later |
| Tools, agents and workflows | Coordinate multiple steps or capabilities |
| Developer platform | API keys and broader capability access |
| Production readiness | Rate limits, usage/billing, CI, monitoring and deployment |
| Documentation publishing | Host the static docs site and keep public guides/API references current with each product change; see the [documentation policy](README.md#product-documentation-website) |

Keep future work aligned with the [product context](../AI_Mohalla_Application_Context.md): users ask for outcomes, not models. Choose the next slice explicitly before expanding scope.
