---
title: "Choose a priority"
description: "Understand how Balanced, Quality, Speed, and Cost influence routing."
---

A priority changes how Mohalla ranks eligible candidates. Availability, model capabilities, account limits, and the request itself can affect which candidates are eligible.

| Priority | When to use it |
| --- | --- |
| **Balanced** (`balanced`) | Use the default for general requests without a strong preference. |
| **Quality** (`quality`) | Give more weight to configured quality signals for a demanding task. |
| **Speed** (`speed`) | Favor candidates estimated to respond faster. |
| **Cost** (`cost`) | Favor candidates estimated to use fewer resources. |

The same model can be selected under multiple priorities. Estimates depend on the configured catalog and routing policy. Check [Usage & Billing](/using/providers-and-billing/#usage-and-billing) for Mohalla credit usage and [Experiment Labs](/using/experiment-labs/) to compare explicitly selected configurations.
