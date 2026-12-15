# Developer context and onboarding

AI Mohalla is an outcome-first orchestration workspace. Users describe what they want to accomplish and choose priorities. The backend determines which capabilities can help. The [application context](../AI_Mohalla_Application_Context.md) defines the wider product vision. The [roadmap](roadmap.md) tracks what is implemented and what remains.

## First contribution

1. Follow the [repository setup](../README.md) with SQLite, mock inference, and sandbox payments. Apply migrations before starting the API.
2. Sign up locally, send a Chat message, and inspect its trace. Import a workflow template and inspect its execution in History. Start the Labs worker and run a small comparison if changing execution, adapters, or persistence.
3. Use the [architecture map](architecture.md) to follow the relevant entry point from the UI or HTTP API through routing, provider dispatch, and saved records.
4. Run the relevant checks before and after changes. Review the [UI conventions](ui-design.md) for frontend work and the [documentation guide](README.md) for public and contributor docs.

## Decisions and rationale

| Decision | Rationale |
| --- | --- |
| Keep policy in backend orchestration | The same API entry point should behave consistently across clients. Use goal and preference at outcome-first entry points. |
| Keep catalogs and adapters separate | Catalogs describe candidate eligibility and relative strengths. Adapters translate provider protocols, normalize errors and usage, and keep client code independent of vendor APIs. |
| Preserve the legacy routing policy | A fixed baseline permits replay and comparisons as policies evolve. Store the request-scoped evidence needed to understand the selection later. |
| Persist failures and unknown outcomes | A client disconnect or provider timeout can occur after dispatch. Callers need reliable saved state to recover without blind duplicate execution. |
| Keep Labs choices explicit | Comparisons need fixed configurations and visible failures. Substitute candidates only in an execution surface with an explicit fallback contract. |
| Use SQLite for onboarding and Postgres for shared environments | Local development runs offline. Concurrency, locking, and migration behavior need verification on Postgres. |
| Generate the OpenAPI reference | Reference tables and downloadable schema follow the backend. Handwritten guides focus on integration sequences, authentication, runtime errors, and streaming. |

The project's research question concerns routing trade-offs across task fit, quality, cost, latency, and reliability. Configured metadata and mock responses support development and reproducibility. The held-out study evaluates whether those decisions improve outcomes. See the active [measurable routing plan](plans/03-measurable-routing.md) and the historical [integrated prototype plan](plans/02-integrated-platform-v0.1.md).

## Development boundaries

- Use [runtime configuration](runtime.md) for changes to deployment, credentials, migration tracking, or startup seeds. Keep test and example credentials synthetic.
- Preserve ownership, session behavior, and nullable metadata in existing records. Cover the relevant execution surface when changing shared provider or persistence code.
- Use the public docs to describe observable behavior. Retain implementation decisions and research scope in contributor docs and plans.
