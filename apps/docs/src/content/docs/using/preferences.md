---
title: "Choose a preference"
description: "Understand quality, speed, cost and balanced priorities."
---

Preferences tell the router which characteristics to prioritize.

| Interface choice | API value | Priority |
| --- | --- | --- |
| Balanced | `balanced` | Quality, cost, and latency together |
| Quality | `quality` | Higher expected quality |
| Speed | `speed` | Lower expected latency |
| Lower cost (Cost on the homepage) | `cost` | Lower estimated cost |

Balanced is the default. Several preferences can select the same capability.

Mohalla classifies the task using keywords, then scores eligible capabilities. Catalog-aware routing uses available quality and latency evidence and list-price estimates. When measurements are missing, it can use configured quality tiers and mark cost or speed as unknown. Legacy routing uses configured tiers for all three priorities.

The selected capability and its explanation appear in the trace. For API clients, [routing settings](/developers/workspace-and-labs/) let you set constraints such as an estimated-cost limit. Estimates depend on catalog information and token counts. Actual provider charges can differ.
