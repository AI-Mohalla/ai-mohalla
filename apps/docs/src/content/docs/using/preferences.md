---
title: "Choose a preference"
description: "Understand quality, speed, cost and balanced priorities."
---

Preferences tell the router which characteristics to prioritize. They are not price caps, guaranteed response times, or measured quality scores.

| Interface choice | API value | Priority | Current seeded selection |
| --- | --- | --- | --- |
| Balanced | `balanced` | Quality, cost, and latency together | Mohalla Fast |
| Best quality | `quality` | Higher quality tier | Mohalla Strong |
| Fastest | `speed` | Lower latency tier | Mohalla Fast |
| Lowest cost | `cost` | Lower cost tier | Mohalla Fast |

Balanced is the default. It can select the same capability as another preference; the system does not need a different model for every button.

## How the choice is made

Mohalla classifies the task using simple keywords, excludes unavailable capabilities and unsupported specialists, then scores eligible capabilities using their quality, cost, and latency tiers. A capability declaring `other` is treated as general-purpose. Both built-in entries currently support every recognized task category. Their different metadata makes preferences affect selection.

The catalog may change as the instance operator adds or updates capabilities. A preference expresses intent; the selected capability is reported in the trace.

## What the tiers mean

Quality, cost, and latency tiers run from 1 to 3. Higher quality is favored for Best quality; lower cost and latency are favored for Lowest cost and Fastest.

The tiers are configured metadata. They do not prove that a particular response is correct, reveal token usage, or tell you how much a provider will charge. There is no billing or token-cost calculation in this preview.

Selection explanations include a routing policy version and a weighted score between 0 and 1. That score expresses the configured trade-off; it is not a probability that the answer is correct. Equal scores prefer an eligible default, then a stable capability ID. If no capability supports the task, the run fails instead of calling an unsupported specialist.

## When to change a preference

Use Best quality for a task where depth matters; try Fastest when waiting matters more; use Lowest cost when economy is the priority. Always inspect the result. Changing a preference does not enable retries or fallback if a capability fails.
