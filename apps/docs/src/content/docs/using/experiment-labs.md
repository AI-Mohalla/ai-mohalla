---
title: "Experiment Labs"
description: "Compare explicit configurations, inspect saved outputs, and record assessments."
---

Open **Experiment Labs → New comparison** in the signed-in workspace. Tasks use automatic routing; Labs deliberately uses your selected configurations without substitution or fallback.

## Configure and review

Enter one text task you have permission to use. Choose 2–3 candidates and optional additional instructions for each. Expand the effective prompt to inspect what will be sent. The same model can appear with different instructions. Only configured candidates are offered.

Execution limits allow 1–3 repetitions and up to 4,096 output tokens per call (2,048 by default). Review the total call count before choosing **Start comparison**. A comparison makes at most nine sequential calls, with a ten-minute deadline from submission and up to 60 seconds per call. Token limits are not spending guarantees. Mock mode is clearly marked and does not measure real model quality.

## Leave and return

The instance's worker processes saved comparisons independently of your browser. Reopen them from Labs at any time. **Queued** means waiting for a worker; **running** shows real completed-call counts. Failed candidates stay visible alongside successful outputs. If a worker stops unexpectedly, recovery preserves uncertainty rather than silently retrying a paid call.

**Stop future calls** prevents new dispatches. An active call may finish and incur usage. Only one queued/running comparison per account is allowed. If submission loses its connection, inspect saved comparisons before submitting again.

## Compare and assess

Wide screens show candidates side by side; narrow screens use candidate tabs. Each repetition retains its own output, status, timing and reported usage. Unknown counts remain unknown.

Add an **Acceptable**, **Needs changes**, or **Unusable** assessment with notes. Alternatively check whether output is valid JSON or contains required case-sensitive phrases. Assessments retain author/time/version provenance. These checks do not establish factual correctness or create a universal quality score.

## Export and repeat

**Export JSON** downloads configurations, outputs, failures, usage, limitations and assessments. Exports contain your supplied text; handle them as private material. Hosted model revisions may change, so repeated output is not guaranteed.

**Duplicate comparison** and **Compare this task** open a new draft for review. Neither performs additional model calls until you explicitly start.
