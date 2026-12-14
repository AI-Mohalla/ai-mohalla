"use client";
import { DragEvent, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
    addEdge,
    Background,
    Controls,
    Handle,
    MiniMap,
    Position,
    ReactFlow,
    ReactFlowProvider,
    useEdgesState,
    useNodesState,
    useReactFlow,
    type Connection,
    type Edge,
    type Node,
    type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api, Notice } from "../client";
import { Icon } from "../../components/ui-icon";
import { Badge, StatusIndicator, useToast } from "../../components/ui";
import { NodeInspector } from "./node-inspector";
import {
    apiGraphToFlow,
    flowToApiGraph,
    type FlowNodeData,
    type ModelOption,
    type WorkflowDetail,
    type WorkflowExecutionDetail,
    type WorkflowNodeType,
    type WorkflowSummary,
} from "./types";

const NODE_LIBRARY: { type: WorkflowNodeType; label: string; desc: string }[] = [
    { type: "input", label: "Input", desc: "Initial prompt & variables" },
    { type: "ai_agent", label: "AI Agent", desc: "Role, model, instructions & retries" },
    { type: "conditional", label: "Conditional", desc: "True / false branch & loop gate" },
    { type: "router", label: "Router", desc: "Multi-rule path routing" },
    { type: "human_approval", label: "Human Approval", desc: "Pause & collect human decision" },
    { type: "tool", label: "Tool", desc: "Calculator, JSON, Docs, HTTPS" },
    { type: "utility", label: "Utility", desc: "Merge, template, extract, transform" },
    { type: "output", label: "Output", desc: "Aggregate final deliverable" },
];

function toneForType(t: WorkflowNodeType): string {
    if (t === "input" || t === "output") return "sage";
    if (t === "ai_agent") return "olive";
    if (t === "conditional" || t === "router" || t === "human_approval") return "peach";
    return "lavender";
}

function MohallaWorkflowNode({ data, selected }: NodeProps<Node<FlowNodeData>>) {
    const tone = toneForType(data.node_type);
    const hasBranchHandles = data.node_type === "conditional" || data.node_type === "human_approval";
    const statusClass = data.execStatus ? `wf-exec-${data.execStatus}` : "";

    return (
        <div className={`wf-node wf-node-${tone} ${statusClass} ${selected ? "is-selected" : ""}`}>
            {data.node_type !== "input" && (
                <Handle type="target" position={Position.Left} className="wf-handle" />
            )}

            <div className="wf-node-head">
                <span className="wf-node-cat">{data.node_type.replace("_", " ").toUpperCase()}</span>
                {data.execStatus ? (
                    <StatusIndicator value={data.execStatus} />
                ) : (
                    <span className="wf-node-badge">Ready</span>
                )}
            </div>

            <strong>{data.name}</strong>

            {data.node_type === "ai_agent" && (
                <span className="wf-node-role">
                    {String(data.config.role || "Agent")} · {String(data.config.model_id || data.config.model_registry_id || "gpt-4o-mini")}
                </span>
            )}
            {data.node_type === "conditional" && (
                <span className="wf-node-role">
                    {String(data.config.field || "field")} {String(data.config.operator || "equals")} {String(data.config.value ?? "")}
                </span>
            )}
            {data.node_type === "tool" && (
                <span className="wf-node-role">Tool: {String(data.config.tool_name || "calculator")}</span>
            )}
            {data.execDurationMs !== undefined && data.execDurationMs !== null && (
                <p className="wf-node-detail">
                    {data.execDurationMs} ms{data.execIterations && data.execIterations > 1 ? ` · ${data.execIterations} runs` : ""}
                </p>
            )}

            {data.node_type !== "output" && !hasBranchHandles && (
                <Handle type="source" position={Position.Right} className="wf-handle" />
            )}
            {hasBranchHandles && (
                <>
                    <Handle
                        type="source"
                        id="true"
                        position={Position.Right}
                        style={{ top: "36%" }}
                        className="wf-handle wf-handle-true"
                        title="Approved / True branch"
                    />
                    <Handle
                        type="source"
                        id="false"
                        position={Position.Right}
                        style={{ top: "74%" }}
                        className="wf-handle wf-handle-false"
                        title="Rejected / False loop branch"
                    />
                </>
            )}
        </div>
    );
}

const nodeTypes = { mohalla: MohallaWorkflowNode };

function defaultStarterGraph(): { nodes: Node<FlowNodeData>[]; edges: Edge[] } {
    return apiGraphToFlow({
        nodes: [
            {
                node_key: "input",
                node_type: "input",
                name: "Task Input",
                position: { x: 60, y: 160 },
                config: { default_prompt: "Analyze this product idea and propose a technical plan." },
                input_mapping: {},
                output_mapping: {},
            },
            {
                node_key: "agent_1",
                node_type: "ai_agent",
                name: "Architect",
                position: { x: 360, y: 160 },
                config: {
                    role: "Architect",
                    model_registry_id: "anthropic-claude-sonnet",
                    provider_key: "anthropic",
                    model_id: "claude-sonnet-4-20250514",
                    temperature: 0.3,
                    max_output_tokens: 2048,
                    timeout_seconds: 60,
                    max_retries: 1,
                    output_format: "text",
                },
                input_mapping: {},
                output_mapping: {},
            },
            {
                node_key: "output",
                node_type: "output",
                name: "Final Output",
                position: { x: 660, y: 160 },
                config: { output_template: "{{agent_1.output}}" },
                input_mapping: {},
                output_mapping: {},
            },
        ],
        edges: [
            { edge_key: "e1", source_node_key: "input", target_node_key: "agent_1" },
            { edge_key: "e2", source_node_key: "agent_1", target_node_key: "output" },
        ],
    });
}

function StudioInner() {
    const searchParams = useSearchParams();
    const requestedId = searchParams.get("id");
    const { screenToFlowPosition } = useReactFlow();
    const { pushToast } = useToast();

    const [workflows, setWorkflows] = useState<WorkflowSummary[]>([]);
    const [models, setModels] = useState<ModelOption[]>([]);
    const [workflowId, setWorkflowId] = useState<string | null>(null);
    const [name, setName] = useState("Untitled Workflow");
    const [description, setDescription] = useState("");
    const [versionNumber, setVersionNumber] = useState(1);

    const starter = defaultStarterGraph();
    const [nodes, setNodes, onNodesChange] = useNodesState<Node<FlowNodeData>>(starter.nodes);
    const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(starter.edges);
    const [selectedNodeId, setSelectedNodeId] = useState<string | null>("agent_1");
    const [inspectorTab, setInspectorTab] = useState<"config" | "inspect" | "logs">("config");
    const [mobilePane, setMobilePane] = useState<"canvas" | "nodes" | "inspector">("canvas");

    const [runPrompt, setRunPrompt] = useState("");
    const [execution, setExecution] = useState<WorkflowExecutionDetail | null>(null);
    const [pastExecutions, setPastExecutions] = useState<{ id: string; status: string; created_at: string }[]>([]);
    const [estCredits, setEstCredits] = useState<number>(2);
    const [validationIssues, setValidationIssues] = useState<string[]>([]);
    const [busy, setBusy] = useState(false);
    const [statusNote, setStatusNote] = useState("");
    const [error, setError] = useState("");

    const undoStack = useRef<{ nodes: Node<FlowNodeData>[]; edges: Edge[] }[]>([]);
    const redoStack = useRef<{ nodes: Node<FlowNodeData>[]; edges: Edge[] }[]>([]);
    const eventSourceRef = useRef<EventSource | null>(null);

    const pushUndo = useCallback((currNodes: Node<FlowNodeData>[], currEdges: Edge[]) => {
        undoStack.current.push({
            nodes: JSON.parse(JSON.stringify(currNodes)),
            edges: JSON.parse(JSON.stringify(currEdges)),
        });
        if (undoStack.current.length > 25) undoStack.current.shift();
        redoStack.current = [];
    }, []);

    const loadWorkflow = useCallback(async (id: string) => {
        setError("");
        try {
            const detail = await api<WorkflowDetail>(`/workflows/${id}`);
            const flow = apiGraphToFlow(detail.graph);
            setWorkflowId(detail.id);
            setName(detail.name);
            setDescription(detail.description);
            setVersionNumber(detail.version_number);
            setNodes(flow.nodes);
            setEdges(flow.edges);
            setEstCredits(detail.validation.estimated_credits);
            setValidationIssues(detail.validation.issues.map(i => i.message));
            setSelectedNodeId(flow.nodes[0]?.id || null);
            const inpNode = detail.graph.nodes.find(n => n.node_type === "input");
            setRunPrompt(String(inpNode?.config?.default_prompt || ""));
            const execs = await api<{ id: string; status: string; created_at: string }[]>(`/workflows/${id}/executions`);
            setPastExecutions(execs);
            setExecution(null);
            undoStack.current = [];
            redoStack.current = [];
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not load workflow.");
        }
    }, [setEdges, setNodes]);

    const refreshWorkflowList = useCallback(async () => {
        const list = await api<WorkflowSummary[]>("/workflows");
        setWorkflows(list);
        return list;
    }, []);

    useEffect(() => {
        let active = true;
        async function init() {
            try {
                const [wfList, modelList] = await Promise.all([
                    api<WorkflowSummary[]>("/workflows"),
                    api<ModelOption[]>("/models"),
                ]);
                if (!active) return;
                setWorkflows(wfList);
                setModels(modelList);
                if (requestedId) {
                    await loadWorkflow(requestedId);
                } else if (wfList.length > 0 && wfList[0]) {
                    await loadWorkflow(wfList[0].id);
                }
            } catch (err) {
                if (active) setError(err instanceof Error ? err.message : "Could not initialize Developer Mode.");
            }
        }
        void init();
        return () => {
            active = false;
            eventSourceRef.current?.close();
        };
    }, [loadWorkflow, requestedId]);

    useEffect(() => {
        if (!execution) {
            setNodes(prev =>
                prev.map(n => ({
                    ...n,
                    data: { ...n.data, execStatus: undefined, execDurationMs: undefined, execIterations: undefined },
                }))
            );
            setEdges(prev => prev.map(e => ({ ...e, animated: false })));
            return;
        }
        setNodes(prev =>
            prev.map(n => {
                const runs = execution.node_executions.filter(ne => ne.node_key === n.id);
                const latest = runs[runs.length - 1];
                return {
                    ...n,
                    data: {
                        ...n.data,
                        execStatus: latest?.status,
                        execDurationMs: latest?.duration_ms ?? null,
                        execIterations: runs.length || undefined,
                    },
                };
            })
        );
        const runningKeys = new Set(
            execution.node_executions.filter(ne => ne.status === "running").map(ne => ne.node_key)
        );
        setEdges(prev =>
            prev.map(e => ({
                ...e,
                animated: execution.status === "running" && (runningKeys.has(e.target) || runningKeys.has(e.source)),
            }))
        );
    }, [execution, setEdges, setNodes]);

    const onConnect = useCallback(
        (connection: Connection) => {
            pushUndo(nodes, edges);
            const label =
                connection.sourceHandle === "true"
                    ? "true"
                    : connection.sourceHandle === "false"
                    ? "false"
                    : undefined;
            setEdges(eds => addEdge({ ...connection, label }, eds));
        },
        [edges, nodes, pushUndo, setEdges]
    );

    function addNodeAt(type: WorkflowNodeType, position: { x: number; y: number }) {
        pushUndo(nodes, edges);
        const id = `${type}_${Date.now().toString().slice(-4)}`;
        const defaultConfig: Record<string, unknown> =
            type === "ai_agent"
                ? {
                      role: "Researcher",
                      model_registry_id: models[0]?.id || "openai-gpt-4o-mini",
                      provider_key: models[0]?.provider_key || "openai_compatible",
                      model_id: models[0]?.model_id || "gpt-4o-mini",
                      temperature: 0.3,
                      max_output_tokens: 2048,
                      timeout_seconds: 60,
                      max_retries: 1,
                      output_format: "text",
                  }
                : type === "conditional"
                ? { field: "reviewer.status", operator: "equals", value: "approved", max_iterations: 2, on_max_iterations: "fail" }
                : type === "tool"
                ? { tool_name: "calculator", tool_input: "{{input.prompt}}" }
                : type === "utility"
                ? { operation: "merge_outputs" }
                : type === "router"
                ? { routes: [] }
                : {};

        const newNode: Node<FlowNodeData> = {
            id,
            type: "mohalla",
            position,
            data: {
                node_type: type,
                name: NODE_LIBRARY.find(n => n.type === type)?.label || type,
                config: defaultConfig,
                input_mapping: {},
                output_mapping: {},
            },
        };
        setNodes(prev => [...prev, newNode]);
        setSelectedNodeId(id);
        setInspectorTab("config");
        setMobilePane("canvas");
    }

    function onDrop(event: DragEvent) {
        event.preventDefault();
        const type = event.dataTransfer.getData("application/mohalla-node") as WorkflowNodeType;
        if (!type) return;
        const pos = screenToFlowPosition({ x: event.clientX, y: event.clientY });
        addNodeAt(type, pos);
    }

    function updateNodeData(nodeId: string, patch: Partial<FlowNodeData>) {
        setNodes(prev =>
            prev.map(n => (n.id === nodeId ? { ...n, data: { ...n.data, ...patch } } : n))
        );
    }

    function deleteNode(nodeId: string) {
        pushUndo(nodes, edges);
        setNodes(prev => prev.filter(n => n.id !== nodeId));
        setEdges(prev => prev.filter(e => e.source !== nodeId && e.target !== nodeId));
        if (selectedNodeId === nodeId) setSelectedNodeId(null);
    }

    function undo() {
        const snap = undoStack.current.pop();
        if (!snap) return;
        redoStack.current.push({
            nodes: JSON.parse(JSON.stringify(nodes)),
            edges: JSON.parse(JSON.stringify(edges)),
        });
        setNodes(snap.nodes);
        setEdges(snap.edges);
    }

    function redo() {
        const snap = redoStack.current.pop();
        if (!snap) return;
        undoStack.current.push({
            nodes: JSON.parse(JSON.stringify(nodes)),
            edges: JSON.parse(JSON.stringify(edges)),
        });
        setNodes(snap.nodes);
        setEdges(snap.edges);
    }

    async function validateDraft() {
        setError("");
        try {
            const graph = flowToApiGraph(nodes, edges);
            const res = await api<WorkflowDetail["validation"]>("/workflows/validate", {
                method: "POST",
                body: JSON.stringify(graph),
            });
            setEstCredits(res.estimated_credits);
            setValidationIssues(res.issues.map(i => i.message));
            setStatusNote(res.valid ? `Valid · ~${res.estimated_credits} est. cr` : "Validation issues found.");
            pushToast(
                res.valid ? `Graph valid (~${res.estimated_credits} est. credits)` : "Graph has validation issues.",
                res.valid ? "success" : "error"
            );
            return res.valid;
        } catch (err) {
            setError(err instanceof Error ? err.message : "Validation failed.");
            return false;
        }
    }

    async function saveWorkflow(): Promise<string | null> {
        setBusy(true);
        setError("");
        setStatusNote("");
        try {
            const graph = flowToApiGraph(nodes, edges);
            if (workflowId) {
                const updated = await api<WorkflowDetail>(`/workflows/${workflowId}`, {
                    method: "PUT",
                    body: JSON.stringify({ name, description, graph }),
                });
                setVersionNumber(updated.version_number);
                setEstCredits(updated.validation.estimated_credits);
                setValidationIssues([]);
                setStatusNote(`Saved v${updated.version_number}`);
                pushToast(`Saved "${updated.name}" (v${updated.version_number}).`, "success");
                await refreshWorkflowList();
                return updated.id;
            } else {
                const created = await api<WorkflowDetail>("/workflows", {
                    method: "POST",
                    body: JSON.stringify({ name, description, graph }),
                });
                setWorkflowId(created.id);
                setVersionNumber(created.version_number);
                setEstCredits(created.validation.estimated_credits);
                setValidationIssues([]);
                setStatusNote("Saved v1");
                pushToast(`Created "${created.name}" (v1).`, "success");
                await refreshWorkflowList();
                return created.id;
            }
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not save workflow.");
            return null;
        } finally {
            setBusy(false);
        }
    }

    async function importMarriagePortal() {
        setBusy(true);
        setError("");
        try {
            const imported = await api<WorkflowDetail>("/workflows/templates/marriage-portal/import", {
                method: "POST",
                body: "{}",
            });
            await refreshWorkflowList();
            await loadWorkflow(imported.id);
            setStatusNote("Imported Marriage Portal");
            pushToast("Imported Marriage Portal multi-agent workflow.", "success");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not import template.");
        } finally {
            setBusy(false);
        }
    }

    async function duplicateCurrent() {
        if (!workflowId) return;
        setBusy(true);
        try {
            const copy = await api<WorkflowDetail>(`/workflows/${workflowId}/duplicate`, {
                method: "POST",
                body: "{}",
            });
            await refreshWorkflowList();
            await loadWorkflow(copy.id);
            setStatusNote("Duplicated");
            pushToast(`Created copy "${copy.name}".`, "success");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not duplicate workflow.");
        } finally {
            setBusy(false);
        }
    }

    async function saveAsTemplate() {
        if (!workflowId) return;
        setBusy(true);
        setError("");
        try {
            const tpl = await api<{ name: string }>(`/workflows/${workflowId}/save-template`, {
                method: "POST",
                body: JSON.stringify({ name: `${name} Template`, category: "Custom" }),
            });
            setStatusNote(`Template "${tpl.name}" saved`);
            pushToast(`Saved private template "${tpl.name}".`, "success");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not save workflow as template.");
        } finally {
            setBusy(false);
        }
    }

    function subscribeExecution(execId: string) {
        eventSourceRef.current?.close();
        const es = new EventSource(`/backend/v1/workflow-executions/${execId}/events`);
        eventSourceRef.current = es;
        es.addEventListener("snapshot", ev => {
            try {
                const payload = JSON.parse((ev as MessageEvent).data) as WorkflowExecutionDetail;
                setExecution(payload);
            } catch {}
        });
        es.addEventListener("done", ev => {
            try {
                const payload = JSON.parse((ev as MessageEvent).data) as WorkflowExecutionDetail;
                setExecution(payload);
                if (payload.status === "waiting_for_approval" && payload.paused_node_key) {
                    setSelectedNodeId(payload.paused_node_key);
                    setInspectorTab("inspect");
                    setMobilePane("inspector");
                }
                window.dispatchEvent(new Event("mohalla-usage-updated"));
            } catch {}
            es.close();
        });
        es.onerror = () => {
            es.close();
        };
    }

    async function runWorkflow() {
        setError("");
        const savedId = await saveWorkflow();
        if (!savedId) return;
        setBusy(true);
        try {
            const started = await api<WorkflowExecutionDetail>(`/workflows/${savedId}/execute`, {
                method: "POST",
                body: JSON.stringify({
                    input_payload: { prompt: runPrompt.trim() },
                    run_async: true,
                }),
            });
            setExecution(started);
            setInspectorTab("logs");
            subscribeExecution(started.id);
            const execs = await api<{ id: string; status: string; created_at: string }[]>(`/workflows/${savedId}/executions`);
            setPastExecutions(execs);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Execution could not start.");
        } finally {
            setBusy(false);
        }
    }

    async function stopExecution() {
        if (!execution) return;
        try {
            const updated = await api<WorkflowExecutionDetail>(`/workflow-executions/${execution.id}/cancel`, {
                method: "POST",
                body: "{}",
            });
            setExecution(updated);
            eventSourceRef.current?.close();
            pushToast("Cancellation requested.", "info");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not cancel execution.");
        }
    }

    async function submitApproval(decision: "approved" | "rejected", feedback: string) {
        if (!execution) return;
        const resumed = await api<WorkflowExecutionDetail>(`/workflow-executions/${execution.id}/approve`, {
            method: "POST",
            body: JSON.stringify({ decision, feedback, run_async: true }),
        });
        setExecution(resumed);
        subscribeExecution(resumed.id);
    }

    function createBlank() {
        const blank = defaultStarterGraph();
        setWorkflowId(null);
        setName("New Workflow");
        setDescription("");
        setVersionNumber(1);
        setNodes(blank.nodes);
        setEdges(blank.edges);
        setExecution(null);
        setPastExecutions([]);
        setValidationIssues([]);
        setSelectedNodeId("agent_1");
        setStatusNote("New draft");
    }

    const selectedNode = nodes.find(n => n.id === selectedNodeId) ?? null;
    const isRunning = execution?.status === "running" || execution?.status === "pending";

    return (
        <div className="wf-ide">
            <header className="wf-toolbar">
                <div className="wf-toolbar-left">
                    <select
                        aria-label="Saved workflows"
                        className="wf-select"
                        value={workflowId || ""}
                        onChange={e => {
                            if (e.target.value) void loadWorkflow(e.target.value);
                        }}
                    >
                        <option value="">Draft workflow</option>
                        {workflows.map(w => (
                            <option key={w.id} value={w.id}>
                                {w.name} (v{w.version_number})
                            </option>
                        ))}
                    </select>
                    <input
                        aria-label="Workflow name"
                        className="wf-name-input"
                        value={name}
                        onChange={e => setName(e.target.value)}
                    />
                    <input
                        aria-label="Workflow description"
                        className="wf-desc-input"
                        placeholder="Short workflow description..."
                        value={description}
                        onChange={e => setDescription(e.target.value)}
                    />
                    <Badge tone="neutral">v{versionNumber}</Badge>
                    <span className="wf-est-badge" title="Pre-execution credit estimate">~{estCredits} cr est.</span>
                    {statusNote && (
                        <span className="ws-help" role="status" aria-live="polite" style={{ margin: 0 }}>
                            {statusNote}
                        </span>
                    )}
                </div>

                <div className="wf-toolbar-meta">
                    <button type="button" className="secondary-button" onClick={createBlank}>New</button>
                    <button type="button" className="secondary-button" disabled={busy} onClick={() => void importMarriagePortal()}>
                        Marriage Portal Demo
                    </button>
                    <button type="button" className="secondary-button" onClick={undo} disabled={!undoStack.current.length}>
                        Undo
                    </button>
                    <button type="button" className="secondary-button" onClick={redo} disabled={!redoStack.current.length}>
                        Redo
                    </button>
                    <button type="button" className="secondary-button" onClick={() => void validateDraft()}>
                        Validate
                    </button>
                    {workflowId && (
                        <>
                            <button type="button" className="secondary-button" disabled={busy} onClick={() => void duplicateCurrent()}>
                                Duplicate
                            </button>
                            <button type="button" className="secondary-button" disabled={busy} onClick={() => void saveAsTemplate()}>
                                Save as Template
                            </button>
                        </>
                    )}
                    <button type="button" className="secondary-button" disabled={busy} onClick={() => void saveWorkflow()}>
                        Save
                    </button>
                    {isRunning ? (
                        <button type="button" className="secondary-button" onClick={() => void stopExecution()}>
                            <Icon name="stop" />Stop
                        </button>
                    ) : (
                        <button type="button" className="button small" disabled={busy} onClick={() => void runWorkflow()}>
                            <Icon name="play" />Run
                        </button>
                    )}
                </div>
            </header>

            <div className="wf-run-bar">
                <label className="sr-only" htmlFor="wf-run-prompt">Workflow task input</label>
                <input
                    id="wf-run-prompt"
                    value={runPrompt}
                    onChange={e => setRunPrompt(e.target.value)}
                    placeholder="Optional task prompt passed to Input node (uses node default if blank)…"
                />
                {pastExecutions.length > 0 && (
                    <select
                        aria-label="Execution history"
                        className="wf-select"
                        value={execution?.id || ""}
                        onChange={async e => {
                            if (!e.target.value) return;
                            const detail = await api<WorkflowExecutionDetail>(`/workflow-executions/${e.target.value}`);
                            setExecution(detail);
                            setInspectorTab("logs");
                        }}
                    >
                        <option value="">Execution history ({pastExecutions.length})</option>
                        {pastExecutions.map(ex => (
                            <option key={ex.id} value={ex.id}>
                                {ex.status} · {new Date(ex.created_at).toLocaleTimeString()}
                            </option>
                        ))}
                    </select>
                )}
                {execution && <StatusIndicator value={execution.status} />}
            </div>

            {(error || validationIssues.length > 0) && (
                <div className="wf-alerts">
                    <Notice error={error} />
                    {validationIssues.length > 0 && (
                        <p className="ws-error" role="alert">
                            Validation: {validationIssues.join(" · ")}
                        </p>
                    )}
                </div>
            )}

            <div className="wf-mobile-bar" role="group" aria-label="Workflow studio panels">
                <button type="button" aria-pressed={mobilePane === "canvas"} onClick={() => setMobilePane("canvas")}>
                    Canvas
                </button>
                <button type="button" aria-pressed={mobilePane === "nodes"} onClick={() => setMobilePane("nodes")}>
                    Nodes ({nodes.length})
                </button>
                <button type="button" aria-pressed={mobilePane === "inspector"} onClick={() => setMobilePane("inspector")}>
                    Inspector
                </button>
            </div>

            <div className="wf-shell" data-mobile-pane={mobilePane}>
                <aside className="wf-palette" aria-label="Node library">
                    <h2>Node Library</h2>
                    <p className="ws-help" style={{ margin: "2px 0 8px" }}>Drag onto canvas or click to insert.</p>
                    <ul className="wf-palette-list">
                        {NODE_LIBRARY.map(item => (
                            <li key={item.type}>
                                <button
                                    type="button"
                                    draggable
                                    className="wf-palette-item wf-palette-btn"
                                    onDragStart={e => e.dataTransfer.setData("application/mohalla-node", item.type)}
                                    onClick={() => addNodeAt(item.type, { x: 240 + nodes.length * 30, y: 120 + (nodes.length % 4) * 40 })}
                                >
                                    <strong>{item.label}</strong>
                                    <span>{item.desc}</span>
                                </button>
                            </li>
                        ))}
                    </ul>
                </aside>

                <div
                    className="wf-canvas-wrap"
                    onDrop={onDrop}
                    onDragOver={e => {
                        e.preventDefault();
                        e.dataTransfer.dropEffect = "move";
                    }}
                >
                    <ReactFlow
                        nodes={nodes}
                        edges={edges}
                        nodeTypes={nodeTypes}
                        onNodesChange={onNodesChange}
                        onEdgesChange={onEdgesChange}
                        onConnect={onConnect}
                        onNodeClick={(_, node) => {
                            setSelectedNodeId(node.id);
                            if (execution && inspectorTab === "logs") setInspectorTab("inspect");
                        }}
                        fitView
                        deleteKeyCode={["Backspace", "Delete"]}
                    >
                        <Background gap={22} size={1} />
                        <Controls />
                        <MiniMap pannable zoomable />
                    </ReactFlow>
                </div>

                <NodeInspector
                    selectedNode={selectedNode}
                    allNodes={nodes}
                    models={models}
                    execution={execution}
                    tab={inspectorTab}
                    onTabChange={setInspectorTab}
                    onUpdateNode={updateNodeData}
                    onDeleteNode={deleteNode}
                    onSubmitApproval={submitApproval}
                />
            </div>
        </div>
    );
}

export function WorkflowStudio() {
    return (
        <ReactFlowProvider>
            <StudioInner />
        </ReactFlowProvider>
    );
}
