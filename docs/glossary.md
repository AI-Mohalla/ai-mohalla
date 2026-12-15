# Product and code terminology

The [application context](../AI_Mohalla_Application_Context.md) defines the wider product vocabulary. Use these meanings for the current workspace and API.

| Term | Meaning |
| --- | --- |
| Goal | Outcome requested in a Chat message or single run. |
| Preference | Routing priority represented by `balanced`, `quality`, `speed`, or `cost`. |
| Capability | Server catalog entry mapping declared task support to a provider and model. Used for single runs and Labs. |
| Model registry | Task, model, and eligibility metadata used by Chat and workflow AI Agent nodes. It can include account-enabled models. |
| Provider | Inference service or local runtime selected through an adapter. |
| Eligibility | Whether a candidate satisfies the constraints enforced by a particular routing surface. |
| Routing decision | Policy-specific ranking, selection, and explanatory details. Admitted single runs can save a versioned record. |
| Registry snapshot | Immutable request-scoped catalog input with a content digest for reproducibility. |
| Attempt | One dispatch to a provider, with an outcome and usage when reported. |
| Delivery state | Whether a request was prevented before dispatch, received a response, or has an uncertain outcome. |
| Fallback | Trying an alternative candidate under the current surface's failure and attempt policy. |
| Run | A single-goal execution created through `POST /v1/runs`. |
| Chat turn | User message and assistant response in a conversation, with routing and step details on the assistant message. |
| Workflow | A saved, versioned graph of steps. An execution references the version it used. |
| AI Agent node | A workflow step that invokes a model under configured instructions and execution settings. |
| Assessment | A human rating or deterministic output check recorded against a Labs execution. |
| Credit | Mohalla's unit for platform usage. Provider-reported tokens and provider invoices are separate records. |
| Contributor | Developer changing the codebase or contributor documentation. |
| Platform developer | Developer integrating with AI Mohalla through its HTTP API. |
