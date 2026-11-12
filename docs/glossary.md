# Product and code terminology

Use these terms consistently in implementation, contributor docs and the future public documentation site. The [product context](../AI_Mohalla_Application_Context.md) defines the wider vision.

| Term | Meaning | Current code or status |
| --- | --- | --- |
| Goal | Outcome requested by a user | `RunCreate.goal`, `Run.goal` |
| Preference | Priority among quality, speed, cost and balance | `Preference`: `quality`, `speed`, `cost`, `balanced` |
| Capability | A cataloged ability that may handle a task | `Capability`, persisted as `CapabilityRow` |
| Model | Concrete model selected by a capability entry | `Capability.model_id` |
| Provider | Service implementation used to execute a capability | `provider_key`, `ProviderAdapter` and adapter factory |
| Registry | Available capability metadata and lookup | `app/registry/catalog.py` |
| Task understanding | Classification of what the goal requires | `TaskUnderstanding`, `TaskType` |
| Routing / selection | Choosing a capability for a goal and preference | `select_capability()` |
| Orchestration | Coordination of understanding, selection, execution, evaluation and recording | `Orchestrator`; currently one capability per run |
| Run | One submitted goal and its execution outcome | `Run`, persisted as `RunRow` |
| Trace | Explanation of selection and execution | `Trace`; flattened into the run database row |
| Evaluation | Assessing whether a result is acceptable | `evaluate_result()` is currently a pass-through stub |
| Fallback | Trying another capability after a failure | Planned; `fallback_used` remains false |
| Agent | Capability pursuing an objective through multiple actions | Product vision; not implemented |
| Tool | External or specialized operation contributing to a goal | Product vision; not implemented |
| Workflow | Multiple coordinated steps toward an outcome | Planned; current orchestration has one execution step |
| Contributor | Developer changing the AI Mohalla codebase | Audience for this engineering documentation |
| Platform developer | Developer consuming AI Mohalla's public API | Audience for the public product documentation |
