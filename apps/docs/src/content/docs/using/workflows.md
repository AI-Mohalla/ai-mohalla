---
title: "Build and run workflows"
description: "Import a template, configure a graph, and inspect its execution."
---

Open **Templates** to preview a system template or a private template you saved. Select a template and import an editable copy into **Developer Mode**. The system catalog includes AI Research, Software Development, Code Review, Content Creation, Document Analysis, Data Analysis, and Marriage Portal. The examples generate and transform outputs within the workflow.

## Configure and run

1. Import a template or choose **New** in Developer Mode.
2. Use the **Node Library** to add steps. Connect the nodes and select each node to edit its configuration. Use **Input** for the starting data and **Output** for the final result.
3. Choose **Validate**. Resolve graph or reference errors and review the estimated credits. A graph can have up to 100 nodes and 300 edges, subject to your plan's lower limits.
4. Set the Input node's **Default task prompt**. **Run** saves the graph and uses that prompt when the **Run prompt override** field is blank. Enter an override to try a different prompt without changing the saved default. Clear the field to use the default again. Use the execution panel to follow node status and logs.
5. If a Human Approval node pauses the run, review the checkpoint, then approve or reject it. Add feedback if appropriate. Open **History** to inspect the graph version, inputs, and outputs saved for the execution.

| Node | Purpose |
| --- | --- |
| Input and Output | Supply execution inputs and collect the result. |
| AI Agent | Run a configured model or use the workflow engine's default selection. |
| Conditional and Router | Follow configured branches. Conditional feedback loops are bounded. |
| Human Approval | Pause and record an approval or rejection. |
| Tool and Utility | Run a supported operation such as a calculation, JSON validation, or text transformation. |

Saving a workflow creates a version. **Save as Template** keeps a reusable private copy. Rerun from an execution's History detail to use its saved graph version with the original or modified inputs. Use **Stop** to request cancellation. A running provider call can finish before cancellation takes effect.
