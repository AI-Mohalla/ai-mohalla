---
title: "Understand results & traces"
description: "Read the answer, demo indicator and selection details."
---

A completed submission contains a run ID, status, answer text, an optional error, and an optional trace. The interface shows the answer and lets you expand **Behind the answer**.

## The answer and demo indicator

A successful live run contains the provider’s answer. **Demo response** means the mock adapter was used, because the instance is running with `PROVIDER_MODE=mock`. Mock output demonstrates routing and includes your submitted goal; it does not accomplish that goal using a live model.

Copying an answer copies its text, not the entire trace.

## What the trace tells you

| Detail | Meaning |
| --- | --- |
| Capability | The registered capability selected for this goal |
| Why | The task category, preference, and metadata behind the selection |
| Provider | The adapter that actually executed, including `mock` in demo mode |
| Latency | Execution time in milliseconds; not total browser-to-browser waiting time |
| Cost tier | Relative configured tier, from 1 to 3; not an invoice or measured cost |
| Fallback used | Whether another capability was tried; currently always false |

The API also includes the capability ID. When execution begins, latency excludes the routing and database-save stages. A quick mock response can report 0 ms.

## Failed runs

A run can complete with `status: failed`. A provider timeout, an unavailable catalog, or a configuration issue may cause this. If capability selection never completed, there may be no trace.

A transport error is different: the API might be unreachable, reject the input, or be unable to save the run. The [API error guide](/developers/errors/) explains the difference for integrations.

## History and verification

Open **Task history** to reopen an owned result without another model call. **Behind the answer** shows requested/reported model identity and known token counts. Older records show missing metadata rather than invented values. If an execution was interrupted, check its saved status before creating another request.

There is no automatic fact-check, independent reviewer, retry, or live fallback in the current release. Use the trace to understand execution, not as proof that an answer is correct.
