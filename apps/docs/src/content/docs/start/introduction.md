---
title: "Meet AI Mohalla"
description: "Understand the goal-first experience and what is available today."
---

AI Mohalla brings different AI capabilities behind one goal-first experience. Tell it what you want to accomplish and what matters most. Mohalla chooses a suitable capability and returns an answer with an explanation of what ran.

You do not need to choose a model to use the interface.

## Two ways to use Mohalla

- **Use the interface.** Describe a goal, select a preference, and read the result. Start with [your first goal](/using/your-first-goal/).
- **Build with the API.** Submit goals from your application and handle results and traces. Start with the [API quickstart](/developers/quickstart/).

## What is available today?

The current preview handles text goals with one selected capability per run. It includes four preferences, two seeded capabilities, mock or OpenAI-compatible execution, and an explanatory trace.

:::note[Development preview]
Email/password signup is available at `/signup` on your Mohalla instance. No hosted product address is configured in this project. Use an instance provided by its operator, or [run the local preview](/start/quickstart/). The documentation site itself does not run model requests.
:::

## A few useful terms

**Goal** is the outcome you request. **Preference** tells Mohalla what to prioritize. A **capability** is a registered way to handle a task. A **run** is one submission; its **trace** explains the selection and execution.

A capability is not necessarily a separate provider. The current Fast and Strong entries use the same adapter family with different metadata and configurable models.

## What comes later?

The product vision includes agents, tools, multi-step workflows, evaluation, and fallback. These are not active features of this preview. See [current limitations](/help/current-limitations/) before relying on a particular behavior.
