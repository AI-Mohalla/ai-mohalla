# Documentation guide

Maintain two distinct documentation tracks. Both need to evolve with the product, but they serve different developers and different questions.

| Track | Audience and purpose | Location |
| --- | --- | --- |
| Contributor / engineering | You and developers joining to build AI Mohalla: product intent, onboarding, architecture, decisions, implementation plans and development workflows | This `docs/` folder and the root README |
| Product / public | Regular users of the UI and developers consuming the platform API: how to accomplish tasks and integrate the product | [Documentation website](../apps/docs/README.md) under `apps/docs` |

The [application context](../AI_Mohalla_Application_Context.md) remains the product source of truth. It is broader than the implemented feature set; public guides must distinguish available behavior from the vision.

## Contributor reading path

1. [Developer context and onboarding](project-context.md): product intent, current state, important decisions, first-run path and development cautions.
2. [Root README](../README.md): setup, configuration, tests and troubleshooting.
3. [Architecture](architecture.md): module boundaries, request flow, routing and persistence.
4. [Glossary](glossary.md): consistent product/code names and the distinction between contributors and API consumers.
5. [UI design](ui-design.md): branding, readability and interaction conventions.
6. [Initial slice plan](plans/00-skeleton.md): preserved scope and acceptance criteria for the foundation.
7. [Orchestration core plan](plans/01-orchestration-core.md): product intent, target backend pipelines, production gates and phased implementation; Steps 1 and 2A are implemented.
8. [Roadmap](roadmap.md): implemented scope and future development areas.
9. [Integrated platform prototype plan](plans/02-integrated-platform-v0.1.md): task workspace, shared execution foundation, Experiment Labs, milestone gates and deferred research protocol; local implementation complete; live-provider, Postgres and independent-user validation pending.
10. [Measurable routing plan](plans/03-measurable-routing.md): active engineering major-project refactor, integration decisions, evaluation protocol and delivery sequence.

## Product research

[Product directions research — 13 November 2026](research/2026-11-13-product-directions.md) preserves the earlier commercial landscape and twelve product hypotheses. The clarified direction is an integrated prototype with Experiment Labs, captured in [Plan 02](plans/02-integrated-platform-v0.1.md); the report's commercial shortlist is background rather than the current implementation priority. The application context remains the product source of truth.

Keep durable context and the rationale for significant decisions. Retain useful implementation plans as references and mark their status. Update affected guides with code changes; do not replace developer context with Git history alone. Remove duplicate explanations, temporary audit/review output and disposable screenshots. Test/build results should be freshly checked rather than treated as permanent guarantees in onboarding docs.

## Product documentation website

The product documentation website is implemented under `apps/docs` using Astro Starlight. Its Markdown/MDX guides, search and generated API reference build to a standalone static site. Source remains in this repository so a product change and its public guide can be reviewed together. A separate repo such as `ai-mohalla-docs` can follow if ownership, access or releases become independent. No hosting or extra repository is configured.

Public navigation should serve both audiences:

- **Regular users:** introduction, first goal, preferences, understanding results and traces, examples, troubleshooting and current limitations.
- **Platform developers:** API quickstart, request/response examples, capability discovery, run/error semantics, configuration for local integration and an API reference generated from `/openapi.json`.

Do not present contributor setup as mandatory for every regular user, or expose internal architecture notes as the public help site. Until a hosted product is available, explain which examples need a local running instance. Document authentication and API keys as available only when implemented.

Every user-visible behavior or API change should update its guide/reference in the same PR. Edit public content in `apps/docs/src/content/docs/`; run `pnpm api:generate` and `pnpm api:check` in the docs app for contract changes. Run examples against mock/local mode where possible, use placeholder credentials, and keep contracts tied to the application version. If the site moves to a separate repo, link implementation PRs to matching documentation PRs and define how API references are synchronized.
