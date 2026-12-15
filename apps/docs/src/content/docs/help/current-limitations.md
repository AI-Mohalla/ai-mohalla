---
title: "Current limitations"
description: "Understand the boundaries of inference, accounts, scheduling, and estimates."
---

| Area | Current boundary |
| --- | --- |
| Input | Chat, single runs, and Labs accept text. Paste excerpts or structured text into requests. |
| Routing | The selected model depends on eligibility, configured metadata, preferences, and availability. Routing scores and simple output checks cannot verify answer quality. |
| Accounts | Email/password sessions are supported. Email verification, password reset, OAuth, MFA, and Mohalla developer API keys are future work. |
| Providers | Available models vary by instance, plan, and account connection. Single Runs and Labs use the server capability catalog. Chat and workflows can also use account-connected inference. |
| Scheduling | Labs needs a separate worker. Workflow background execution runs in the API process. A server restart can interrupt it. |
| Billing | Credit estimates are approximate. Live payments depend on the deployment. Separately billed provider usage is subject to the provider's own terms and limits. |
| Integrations | A disconnect or timeout can leave accepted work running or saved. Check the relevant record before resubmitting. |

See [Troubleshooting](/help/troubleshooting/) for recovery steps, or the [API error guide](/developers/errors/) for response handling.
