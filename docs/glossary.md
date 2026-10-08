# Glossary (product → code)

Terms follow [AI_Mohalla_Application_Context.md](../AI_Mohalla_Application_Context.md). Code should use these names unless a standard library forces otherwise.

| Product term | Meaning | Intended code name |
| --- | --- | --- |
| User goal | Outcome the user wants | `UserGoal` / `goal: str` |
| Preference | Quality, speed, cost, or balanced | `Preference` |
| AI capability | Any AI-powered ability that can contribute to a task | `Capability` |
| Model | An AI model that performs one or more tasks | Field on `Capability` (e.g. `model_id`) |
| Agent | Capability that can pursue a longer objective | Later; not in skeleton |
| Tool | External/specialized helper | Later; not in skeleton |
| Provider | Organization or service that exposes capabilities | `provider_key` on `Capability` + adapter |
| Orchestration | Selecting and coordinating capabilities | `apps/api/app/orchestration` |
| Routing | Decision of which capability handles a task | `select` step |
| Workflow | Sequence of activities for a broader objective | Later; skeleton is one step |
| Task understanding | What the goal requires | `TaskUnderstanding` |
| Run | One submitted goal through the pipeline | `Run` |
| Trace | Useful transparency: what ran and why | `Trace` |
| Capability registry | Catalog of available capabilities and traits | `registry` module |

## Preference values

- `quality`
- `speed`
- `cost`
- `balanced`
