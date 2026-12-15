"use client";
import { useState } from "react";
import type { Node } from "@xyflow/react";
import {
    EmptyState,
    ModelTileSelector,
    StatusIndicator,
} from "../../components/ui";
import { Icon } from "../../components/ui-icon";
import type {
    FlowNodeData,
    ModelOption,
    NodeExecutionItem,
    WorkflowExecutionDetail,
} from "./types";

const ROLE_PRESETS = [
    "Researcher",
    "Architect",
    "Developer",
    "Code Reviewer",
    "Data Analyst",
    "Content Writer",
    "Planner",
    "Summarizer",
    "Critic",
];

const OPERATORS = [
    "equals",
    "not_equals",
    "contains",
    "not_contains",
    "starts_with",
    "gt",
    "gte",
    "lt",
    "lte",
    "regex_match",
    "is_empty",
    "not_empty",
];

type Props = {
    selectedNode: Node<FlowNodeData> | null;
    allNodes: Node<FlowNodeData>[];
    models: ModelOption[];
    execution: WorkflowExecutionDetail | null;
    tab: "config" | "inspect" | "logs";
    onTabChange: (t: "config" | "inspect" | "logs") => void;
    onUpdateNode: (nodeId: string, patch: Partial<FlowNodeData>) => void;
    onDeleteNode: (nodeId: string) => void;
    onSubmitApproval: (decision: "approved" | "rejected", feedback: string) => Promise<void>;
};

export function NodeInspector({
    selectedNode,
    allNodes,
    models,
    execution,
    tab,
    onTabChange,
    onUpdateNode,
    onDeleteNode,
    onSubmitApproval,
}: Props) {
    const [approvalFeedback, setApprovalFeedback] = useState("");
    const [approving, setApproving] = useState(false);

    const nodeExecs: NodeExecutionItem[] =
        execution && selectedNode
            ? execution.node_executions.filter(ne => ne.node_key === selectedNode.id)
            : [];
    const latestExec = nodeExecs[nodeExecs.length - 1] ?? null;

    function updateConfig(key: string, value: unknown) {
        if (!selectedNode) return;
        onUpdateNode(selectedNode.id, {
            config: { ...selectedNode.data.config, [key]: value },
        });
    }

    async function decide(decision: "approved" | "rejected") {
        setApproving(true);
        try {
            await onSubmitApproval(decision, approvalFeedback);
            setApprovalFeedback("");
        } finally {
            setApproving(false);
        }
    }

    return (
        <aside className="wf-inspector" aria-label="Node inspector and execution debug">
            <div className="wf-inspector-tabs" role="tablist">
                <button type="button" role="tab" aria-selected={tab === "config"} onClick={() => onTabChange("config")}>
                    Configure
                </button>
                <button type="button" role="tab" aria-selected={tab === "inspect"} onClick={() => onTabChange("inspect")}>
                    Node Run
                </button>
                <button type="button" role="tab" aria-selected={tab === "logs"} onClick={() => onTabChange("logs")}>
                    Logs &amp; Output
                </button>
            </div>

            {tab === "config" && (
                <div className="wf-inspector-body">
                    {!selectedNode ? (
                        <EmptyState
                            icon="settings"
                            title="Select a node"
                            description="Click any node on the canvas to configure its model, instructions, and variable connections."
                        />
                    ) : (
                        <>
                            <div className="ws-between">
                                <span className="eyebrow">
                                    {selectedNode.data.node_type.replace("_", " ").toUpperCase()} · {selectedNode.id}
                                </span>
                                <button
                                    type="button"
                                    className="text-button wf-delete-btn"
                                    onClick={() => onDeleteNode(selectedNode.id)}
                                >
                                    <Icon name="trash" />Delete
                                </button>
                            </div>

                            <label htmlFor="wf-node-name">Node name</label>
                            <input
                                id="wf-node-name"
                                value={selectedNode.data.name}
                                onChange={e => onUpdateNode(selectedNode.id, { name: e.target.value })}
                            />

                            {selectedNode.data.node_type === "input" && (
                                <>
                                    <label htmlFor="wf-default-prompt">Default task prompt</label>
                                    <textarea
                                        id="wf-default-prompt"
                                        rows={4}
                                        value={String(selectedNode.data.config.default_prompt || "")}
                                        onChange={e => updateConfig("default_prompt", e.target.value)}
                                        placeholder="Describe the default task for this workflow…"
                                    />
                                    <p className="ws-help">
                                        Runs use this prompt when the run prompt override is empty.
                                        Downstream nodes can reference <code>{"{{input.prompt}}"}</code>.
                                    </p>
                                </>
                            )}

                            {selectedNode.data.node_type === "ai_agent" && (
                                <>
                                    <label htmlFor="wf-agent-role">Agent role (custom or preset)</label>
                                    <input
                                        id="wf-agent-role"
                                        list="wf-role-presets"
                                        value={String(selectedNode.data.config.role || "")}
                                        onChange={e => updateConfig("role", e.target.value)}
                                        placeholder="e.g. Researcher, Architect, Security Critic"
                                    />
                                    <datalist id="wf-role-presets">
                                        {ROLE_PRESETS.map(r => <option key={r} value={r} />)}
                                    </datalist>

                                    <label id="wf-agent-model-label">Model selection</label>
                                    <div aria-labelledby="wf-agent-model-label">
                                        <ModelTileSelector
                                            compact
                                            columns={1}
                                            models={models}
                                            selectedId={String(selectedNode.data.config.model_registry_id || "")}
                                            onSelect={chosen => {
                                                onUpdateNode(selectedNode.id, {
                                                    config: {
                                                        ...selectedNode.data.config,
                                                        model_registry_id: chosen.id,
                                                        provider_key: chosen.provider_key,
                                                        model_id: chosen.model_id,
                                                    },
                                                });
                                            }}
                                        />
                                    </div>

                                    <label htmlFor="wf-agent-sys">System instructions</label>
                                    <textarea
                                        id="wf-agent-sys"
                                        rows={3}
                                        value={String(selectedNode.data.config.system_instructions || "")}
                                        onChange={e => updateConfig("system_instructions", e.target.value)}
                                    />

                                    <label htmlFor="wf-agent-prompt">Prompt template</label>
                                    <textarea
                                        id="wf-agent-prompt"
                                        rows={4}
                                        value={String(selectedNode.data.config.prompt_template || "")}
                                        onChange={e => updateConfig("prompt_template", e.target.value)}
                                        placeholder="Leave blank to auto-forward connected predecessor outputs, or use {{node_key.output}}"
                                    />
                                    <div className="wf-var-chips">
                                        <span className="ws-help">Variables:</span>
                                        {allNodes
                                            .filter(n => n.id !== selectedNode.id && n.data.node_type !== "output")
                                            .map(n => (
                                                <button
                                                    key={n.id}
                                                    type="button"
                                                    className="wf-var-chip"
                                                    onClick={() => {
                                                        const ref = n.data.node_type === "input" ? "{{input.prompt}}" : `{{${n.id}.output}}`;
                                                        const curr = String(selectedNode.data.config.prompt_template || "");
                                                        updateConfig("prompt_template", curr ? `${curr}\n${ref}` : ref);
                                                    }}
                                                >
                                                    {n.data.node_type === "input" ? "input.prompt" : `${n.id}.output`}
                                                </button>
                                            ))}
                                    </div>

                                    <div className="wf-two-col">
                                        <div>
                                            <label htmlFor="wf-agent-temp">Temperature</label>
                                            <input
                                                id="wf-agent-temp"
                                                type="number"
                                                step="0.1"
                                                min={0}
                                                max={2}
                                                value={Number(selectedNode.data.config.temperature ?? 0.3)}
                                                onChange={e => updateConfig("temperature", Number(e.target.value))}
                                            />
                                        </div>
                                        <div>
                                            <label htmlFor="wf-agent-tokens">Max tokens</label>
                                            <input
                                                id="wf-agent-tokens"
                                                type="number"
                                                min={64}
                                                max={8192}
                                                value={Number(selectedNode.data.config.max_output_tokens ?? 2048)}
                                                onChange={e => updateConfig("max_output_tokens", Number(e.target.value))}
                                            />
                                        </div>
                                        <div>
                                            <label htmlFor="wf-agent-timeout">Timeout (s)</label>
                                            <input
                                                id="wf-agent-timeout"
                                                type="number"
                                                min={1}
                                                max={120}
                                                value={Number(selectedNode.data.config.timeout_seconds ?? 60)}
                                                onChange={e => updateConfig("timeout_seconds", Number(e.target.value))}
                                            />
                                        </div>
                                        <div>
                                            <label htmlFor="wf-agent-retries">Retries</label>
                                            <input
                                                id="wf-agent-retries"
                                                type="number"
                                                min={0}
                                                max={3}
                                                value={Number(selectedNode.data.config.max_retries ?? 1)}
                                                onChange={e => updateConfig("max_retries", Number(e.target.value))}
                                            />
                                        </div>
                                    </div>

                                    <label htmlFor="wf-agent-fmt">Output format</label>
                                    <select
                                        id="wf-agent-fmt"
                                        value={String(selectedNode.data.config.output_format || "text")}
                                        onChange={e => updateConfig("output_format", e.target.value)}
                                    >
                                        <option value="text">Text / Markdown</option>
                                        <option value="json">Structured JSON</option>
                                    </select>
                                </>
                            )}

                            {selectedNode.data.node_type === "conditional" && (
                                <>
                                    <label htmlFor="wf-cond-field">Field path</label>
                                    <input
                                        id="wf-cond-field"
                                        value={String(selectedNode.data.config.field || "")}
                                        onChange={e => updateConfig("field", e.target.value)}
                                        placeholder="e.g. reviewer.status"
                                    />
                                    <label htmlFor="wf-cond-op">Operator</label>
                                    <select
                                        id="wf-cond-op"
                                        value={String(selectedNode.data.config.operator || "equals")}
                                        onChange={e => updateConfig("operator", e.target.value)}
                                    >
                                        {OPERATORS.map(op => <option key={op} value={op}>{op}</option>)}
                                    </select>
                                    <label htmlFor="wf-cond-val">Expected value</label>
                                    <input
                                        id="wf-cond-val"
                                        value={String(selectedNode.data.config.value ?? "")}
                                        onChange={e => updateConfig("value", e.target.value)}
                                    />
                                    <div className="wf-two-col">
                                        <div>
                                            <label htmlFor="wf-cond-iter">Max loop iterations</label>
                                            <input
                                                id="wf-cond-iter"
                                                type="number"
                                                min={1}
                                                max={5}
                                                value={Number(selectedNode.data.config.max_iterations ?? 2)}
                                                onChange={e => updateConfig("max_iterations", Number(e.target.value))}
                                            />
                                        </div>
                                        <div>
                                            <label htmlFor="wf-cond-max">On max reached</label>
                                            <select
                                                id="wf-cond-max"
                                                value={String(selectedNode.data.config.on_max_iterations || "fail")}
                                                onChange={e => updateConfig("on_max_iterations", e.target.value)}
                                            >
                                                <option value="fail">Fail safely</option>
                                                <option value="proceed">Proceed to true</option>
                                            </select>
                                        </div>
                                    </div>
                                    <p className="ws-help">
                                        Connect the top right handle (<code>true</code>) for pass and bottom right handle (<code>false</code>) for loop/fallback.
                                    </p>
                                </>
                            )}

                            {selectedNode.data.node_type === "router" && (
                                <>
                                    <label htmlFor="wf-router-rules">Routing rules (JSON array)</label>
                                    <textarea
                                        id="wf-router-rules"
                                        rows={6}
                                        defaultValue={JSON.stringify(selectedNode.data.config.routes || [], null, 2)}
                                        onBlur={e => {
                                            try {
                                                updateConfig("routes", JSON.parse(e.target.value));
                                            } catch {}
                                        }}
                                    />
                                    <p className="ws-help">Each rule: <code>{'{"field":"node.field","operator":"equals","value":"x","handle":"route_a"}'}</code></p>
                                </>
                            )}

                            {selectedNode.data.node_type === "human_approval" && (
                                <p className="ws-help">
                                    Execution pauses at this node and surfaces upstream output for human approval or rejection with feedback.
                                </p>
                            )}

                            {selectedNode.data.node_type === "tool" && (
                                <>
                                    <label htmlFor="wf-tool-name">Backend tool</label>
                                    <select
                                        id="wf-tool-name"
                                        value={String(selectedNode.data.config.tool_name || "calculator")}
                                        onChange={e => updateConfig("tool_name", e.target.value)}
                                    >
                                        <option value="calculator">Calculator (safe AST math)</option>
                                        <option value="json_validator">JSON Validator</option>
                                        <option value="document_parser">Document Parser</option>
                                        <option value="http_fetch">HTTPS Fetch (SSRF-guarded)</option>
                                    </select>
                                    <label htmlFor="wf-tool-input">Tool input template</label>
                                    <textarea
                                        id="wf-tool-input"
                                        rows={3}
                                        value={String(selectedNode.data.config.tool_input || "")}
                                        onChange={e => updateConfig("tool_input", e.target.value)}
                                        placeholder="e.g. {{input.prompt}}"
                                    />
                                </>
                            )}

                            {selectedNode.data.node_type === "utility" && (
                                <>
                                    <label htmlFor="wf-util-op">Utility operation</label>
                                    <select
                                        id="wf-util-op"
                                        value={String(selectedNode.data.config.operation || "merge_outputs")}
                                        onChange={e => updateConfig("operation", e.target.value)}
                                    >
                                        <option value="merge_outputs">Merge connected outputs</option>
                                        <option value="format_template">Format template</option>
                                        <option value="extract_json">Extract JSON</option>
                                        <option value="text_transform">Transform text</option>
                                    </select>
                                    <label htmlFor="wf-util-tpl">Template / settings</label>
                                    <textarea
                                        id="wf-util-tpl"
                                        rows={3}
                                        value={String(selectedNode.data.config.template || "")}
                                        onChange={e => updateConfig("template", e.target.value)}
                                    />
                                </>
                            )}

                            {selectedNode.data.node_type === "output" && (
                                <>
                                    <label htmlFor="wf-out-tpl">Final output template</label>
                                    <textarea
                                        id="wf-out-tpl"
                                        rows={5}
                                        value={String(selectedNode.data.config.output_template || "")}
                                        onChange={e => updateConfig("output_template", e.target.value)}
                                        placeholder="Optional template like {{developer.output}} or leave empty to aggregate incoming nodes."
                                    />
                                </>
                            )}
                        </>
                    )}
                </div>
            )}

            {tab === "inspect" && (
                <div className="wf-inspector-body">
                    {!execution ? (
                        <EmptyState
                            icon="play"
                            title="No run recorded yet"
                            description="Execute the workflow to inspect per-node inputs, outputs, models, tokens, and retries."
                        />
                    ) : !selectedNode ? (
                        <EmptyState
                            icon="target"
                            title="Pick a node"
                            description="Click any node on the canvas to inspect its execution input, output, and usage."
                        />
                    ) : !latestExec ? (
                        <p className="ws-help">
                            No execution data recorded for <strong>{selectedNode.data.name}</strong> yet.
                        </p>
                    ) : (
                        <div className="wf-run-node-detail">
                            <div className="ws-between">
                                <strong>{latestExec.node_name}</strong>
                                <StatusIndicator value={latestExec.status} />
                            </div>
                            <dl className="ws-metadata" style={{ marginTop: 10 }}>
                                <div><dt>Iterations</dt><dd className="tabular">{nodeExecs.length}</dd></div>
                                <div><dt>Duration</dt><dd className="tabular">{latestExec.duration_ms ?? 0} ms</dd></div>
                                <div>
                                    <dt>Model / Provider</dt>
                                    <dd>{latestExec.model_used || "—"} {latestExec.provider_key ? `(${latestExec.provider_key})` : ""}</dd>
                                </div>
                                <div>
                                    <dt>Retries / Credits</dt>
                                    <dd className="tabular">{latestExec.retry_count} retries · ~{latestExec.estimated_credits} cr</dd>
                                </div>
                            </dl>

                            {latestExec.status === "waiting_for_approval" && (
                                <div className="wf-approval-box">
                                    <h3>Human Approval Required</h3>
                                    <pre className="ws-output">{String((latestExec.output_data || {}).awaiting_review || "")}</pre>
                                    <label htmlFor="wf-approval-fb">Feedback / modifications</label>
                                    <textarea
                                        id="wf-approval-fb"
                                        rows={3}
                                        value={approvalFeedback}
                                        onChange={e => setApprovalFeedback(e.target.value)}
                                        placeholder="Optional feedback passed downstream…"
                                    />
                                    <div className="ws-actions">
                                        <button type="button" className="button" disabled={approving} onClick={() => void decide("approved")}>
                                            <Icon name="check" />Approve &amp; Resume
                                        </button>
                                        <button type="button" className="secondary-button" disabled={approving} onClick={() => void decide("rejected")}>
                                            Reject
                                        </button>
                                    </div>
                                </div>
                            )}

                            {nodeExecs.map(item => (
                                <details key={item.id} open={item.id === latestExec.id} className="wf-iter-card">
                                    <summary>Iteration {item.iteration} · {item.status}</summary>
                                    {item.error && <p className="ws-error">{item.error}</p>}
                                    <span className="eyebrow">INPUT RECEIVED</span>
                                    <pre className="ws-output wf-json-pre">{JSON.stringify(item.input_data || {}, null, 2)}</pre>
                                    <span className="eyebrow">OUTPUT PRODUCED</span>
                                    <pre className="ws-output wf-json-pre">
                                        {typeof (item.output_data || {}).output === "string"
                                            ? String((item.output_data || {}).output)
                                            : JSON.stringify(item.output_data || {}, null, 2)}
                                    </pre>
                                </details>
                            ))}
                        </div>
                    )}
                </div>
            )}

            {tab === "logs" && (
                <div className="wf-inspector-body">
                    {!execution ? (
                        <EmptyState
                            icon="text"
                            title="Waiting for logs"
                            description="Execution timeline events and the aggregated workflow deliverable appear here once a run starts."
                        />
                    ) : (
                        <>
                            <div className="ws-between">
                                <span className="eyebrow">EXECUTION STATUS</span>
                                <StatusIndicator value={execution.status} />
                            </div>
                            <dl className="ws-metadata">
                                <div><dt>Duration</dt><dd className="tabular">{execution.duration_ms ?? 0} ms</dd></div>
                                <div><dt>Est. / Billed credits</dt><dd className="tabular">~{execution.estimated_credits} / {execution.total_credits} cr</dd></div>
                            </dl>
                            {execution.error && <p className="ws-error">{execution.error}</p>}
                            {execution.output_payload?.output ? (
                                <details open className="wf-iter-card">
                                    <summary>Final Workflow Output</summary>
                                    <pre className="ws-output wf-json-pre">{String(execution.output_payload.output)}</pre>
                                </details>
                            ) : null}
                            <span className="eyebrow">EXECUTION LOGS ({execution.logs.length})</span>
                            <ul className="wf-log-list">
                                {execution.logs.map(log => (
                                    <li key={log.id} className={`wf-log-${log.level}`}>
                                        <small>{new Date(log.created_at).toLocaleTimeString()}</small>
                                        <span>{log.message}</span>
                                    </li>
                                ))}
                            </ul>
                        </>
                    )}
                </div>
            )}
        </aside>
    );
}
