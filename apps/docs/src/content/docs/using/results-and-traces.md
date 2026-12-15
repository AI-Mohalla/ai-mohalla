---
title: "Understand results and history"
description: "Inspect Chat responses, workflow executions, single runs, and comparisons."
---

Chat and its saved History records display headings, lists, tables, and code blocks when the reply includes Markdown. In Chat Mode, select **Copy** to copy the original Markdown.

Expand **Routing details** below a response to see the strategy, selected models, steps, and any recorded fallback. Multi-step requests can pass the output of one step into the next. Review the saved response alongside the trace, especially after a partial result or a stream interruption.

## Reopen work in History

Use **History** to find conversations, individual Chat responses, workflow executions, single runs, and Labs comparisons. Use the available type, status, model, search, and date filters to narrow results. Open a record to see the details relevant to that execution type.

| Record | What to inspect |
| --- | --- |
| Chat response | Answer, route, steps, available usage, and fallback details. |
| Workflow execution | Executed graph version, node results and logs, approval state, and outputs. |
| Single run | Submitted goal, answer or failure, selected capability, and available attempt metadata. Older records can have fewer details. |
| Labs comparison | Each candidate and repetition, including failures, usage, and recorded assessments. |

## Interpret estimates and demo output

Mock output lets you explore the workspace with demo responses. Live outputs can still contain mistakes. Routing scores reflect the policy's ranking inputs, and reported usage may be missing. Check the result against the supplied evidence and keep unknown usage distinct from zero usage.

If execution fails, review the saved state before trying again. A connection error can occur after the server has accepted work.
