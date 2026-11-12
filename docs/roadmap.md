# Scope and roadmap

## Implemented

A user submits a goal and a quality/speed/cost/balanced preference. Heuristic routing selects one capability from the registry, executes through a mock or OpenAI-compatible adapter, and saves the result with an explanatory trace. The web UI provides starter prompts, readable results and run details. Evaluation is a pass-through stub.

## Future work

These are planning areas, not implemented features or release commitments.

| Area | Intended outcome |
| --- | --- |
| Identity and access | Users, ownership of runs and API authentication |
| Additional providers and fallback | A second provider and explicit recovery behavior |
| Evaluation experiments | Compare recorded outcomes across quality, cost and latency |
| Tools, agents and workflows | Coordinate multiple steps or capabilities |
| Developer platform | API keys and broader capability access |
| Production readiness | Rate limits, usage/billing, CI, monitoring and deployment |
| User documentation site | Guides for regular users and platform API consumers, plus a versioned API reference; see the [documentation policy](README.md#product-documentation-website) |

Keep future work aligned with the [product context](../AI_Mohalla_Application_Context.md): users ask for outcomes, not models. Choose the next slice explicitly before expanding scope.
