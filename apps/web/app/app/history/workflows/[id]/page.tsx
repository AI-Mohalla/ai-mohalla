"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
    Background,
    Controls,
    Handle,
    Position,
    ReactFlow,
    type Node,
    type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api, Heading, Notice } from "../../../client";
import { Icon } from "../../../../components/ui-icon";
import { SkeletonLines, StatusIndicator, useToast } from "../../../../components/ui";
import {
    apiGraphToFlow,
    type ApiGraph,
    type FlowNodeData,
    type WorkflowExecutionDetail,
} from "../../../workflows/types";

type ExecutionWithVersion = WorkflowExecutionDetail & {
    version_number: number;
    graph: ApiGraph | null;
};

function ExecutedNode({ data }: NodeProps<Node<FlowNodeData>>) {
    const statusClass = data.execStatus ? `wf-exec-${data.execStatus}` : "";
    return (
        <div className={`wf-node wf-node-olive ${statusClass}`}>
            {data.node_type !== "input" && <Handle type="target" position={Position.Left} className="wf-handle" />}
            <div className="wf-node-head">
                <span className="wf-node-cat">{data.node_type.replace("_", " ").toUpperCase()}</span>
                {data.execStatus && <StatusIndicator value={data.execStatus} />}
            </div>
            <strong>{data.name}</strong>
            {data.node_type !== "output" && <Handle type="source" position={Position.Right} className="wf-handle" />}
        </div>
    );
}

const executedNodeTypes = { mohalla: ExecutedNode };

export default function WorkflowExecutionDetailPage() {
    const params = useParams<{ id: string }>();
    const router = useRouter();
    const executionId = params.id;

    const [exec, setExec] = useState<ExecutionWithVersion | null>(null);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [modifiedPrompt, setModifiedPrompt] = useState("");
    const [showModify, setShowModify] = useState(false);
    const [notice, setNotice] = useState("");
    const [error, setError] = useState("");
    const { pushToast } = useToast();

    const load = useCallback(async () => {
        if (!executionId) return;
        setLoading(true);
        try {
            const data = await api<ExecutionWithVersion>(`/workflow-executions/${executionId}`);
            setExec(data);
            setModifiedPrompt(String((data.input_payload || {}).prompt || ""));
            setError("");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not load workflow execution.");
        } finally {
            setLoading(false);
        }
    }, [executionId]);

    useEffect(() => {
        void load();
    }, [load]);

    async function duplicateWorkflow() {
        if (!exec) return;
        setBusy(true);
        try {
            const copy = await api<{ id: string }>(`/workflows/${exec.workflow_id}/duplicate`, {
                method: "POST",
                body: "{}",
            });
            router.push(`/app/workflows?id=${copy.id}`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not duplicate workflow.");
            setBusy(false);
        }
    }

    async function rerun(overridePrompt?: string) {
        if (!exec) return;
        setBusy(true);
        setError("");
        try {
            const payload =
                overridePrompt !== undefined
                    ? { ...exec.input_payload, prompt: overridePrompt }
                    : exec.input_payload;
            const started = await api<{ id: string }>(`/workflow-executions/${exec.id}/rerun`, {
                method: "POST",
                body: JSON.stringify({ input_payload: payload, run_async: false }),
            });
            window.dispatchEvent(new Event("mohalla-usage-updated"));
            router.push(`/app/history/workflows/${started.id}`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not re-run workflow.");
            setBusy(false);
        }
    }

    async function saveAsTemplate() {
        if (!exec) return;
        setBusy(true);
        setError("");
        try {
            const tpl = await api<{ slug: string; name: string }>(`/workflows/${exec.workflow_id}/save-template`, {
                method: "POST",
                body: JSON.stringify({
                    name: `${exec.workflow_name} Template`,
                    category: "Custom",
                }),
            });
            setNotice(`Saved as private template "${tpl.name}".`);
            pushToast(`Saved private template "${tpl.name}".`, "success");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not save template.");
        } finally {
            setBusy(false);
        }
    }

    if (loading) return <SkeletonLines lines={6} />;
    if (!exec) return <Notice error={error || "Execution not found."} />;

    const flow = exec.graph ? apiGraphToFlow(exec.graph) : { nodes: [], edges: [] };
    flow.nodes = flow.nodes.map(n => {
        const runs = exec.node_executions.filter(ne => ne.node_key === n.id);
        const latest = runs[runs.length - 1];
        return { ...n, data: { ...n.data, execStatus: latest?.status } };
    });

    return (
        <>
            <div className="ws-between">
                <Link className="secondary-button" href="/app/history">
                    <Icon name="history" />Back to History
                </Link>
                <StatusIndicator value={exec.status} />
            </div>

            <div style={{ marginTop: "18px" }}>
                <Heading
                    eyebrow={`WORKFLOW EXECUTION · VERSION ${exec.version_number}`}
                    title={exec.workflow_name}
                    description={String((exec.input_payload || {}).prompt || "Executed with default node input.")}
                />
            </div>

            <Notice error={error} />
            {notice && <p className="demo-notice" role="status">{notice}</p>}

            <div className="ws-actions">
                <Link className="button" href={`/app/workflows?id=${exec.workflow_id}`}>
                    <Icon name="workflow" />Open workflow
                </Link>
                <button type="button" className="secondary-button" disabled={busy} onClick={() => void duplicateWorkflow()}>
                    Duplicate workflow
                </button>
                <button type="button" className="secondary-button" disabled={busy} onClick={() => void rerun()}>
                    Re-run same input
                </button>
                <button type="button" className="secondary-button" disabled={busy} onClick={() => setShowModify(v => !v)}>
                    Re-run modified input
                </button>
                {exec.status === "completed" && (
                    <button type="button" className="secondary-button" disabled={busy} onClick={() => void saveAsTemplate()}>
                        Save as template
                    </button>
                )}
            </div>

            {showModify && (
                <section className="ws-card">
                    <label htmlFor="rerun-prompt">Modified task prompt</label>
                    <textarea
                        id="rerun-prompt"
                        rows={3}
                        value={modifiedPrompt}
                        onChange={e => setModifiedPrompt(e.target.value)}
                    />
                    <div className="ws-actions">
                        <button type="button" className="button" disabled={busy} onClick={() => void rerun(modifiedPrompt)}>
                            Run with modified input
                        </button>
                    </div>
                </section>
            )}

            <section className="ws-card">
                <dl className="ws-metadata">
                    <div><dt>Workflow version</dt><dd>v{exec.version_number}</dd></div>
                    <div><dt>Duration</dt><dd>{exec.duration_ms ?? 0} ms</dd></div>
                    <div><dt>Tokens (In / Out)</dt><dd>{exec.total_tokens_in.toLocaleString()} / {exec.total_tokens_out.toLocaleString()}</dd></div>
                    <div><dt>Credits consumed</dt><dd>{exec.total_credits} cr (est. ~{exec.estimated_credits} cr)</dd></div>
                </dl>
            </section>

            {exec.graph && (
                <section className="ws-card">
                    <span className="eyebrow">EXECUTED VERSION GRAPH (v{exec.version_number})</span>
                    <h2>Node Execution Snapshot</h2>
                    <div className="wf-preview-canvas">
                        <ReactFlow
                            nodes={flow.nodes}
                            edges={flow.edges}
                            nodeTypes={executedNodeTypes}
                            fitView
                            nodesDraggable={false}
                            nodesConnectable={false}
                        >
                            <Background gap={20} size={1} />
                            <Controls showInteractive={false} />
                        </ReactFlow>
                    </div>
                </section>
            )}

            {exec.output_payload?.output ? (
                <section className="ws-card">
                    <span className="eyebrow">FINAL WORKFLOW RESULT</span>
                    <pre className="ws-output">{String(exec.output_payload.output)}</pre>
                </section>
            ) : null}

            <section className="ws-card">
                <span className="eyebrow">NODE EXECUTION SEQUENCE ({exec.node_executions.length})</span>
                <h2>Node Inputs, Outputs &amp; Retries</h2>
                <div className="tpl-stage-list">
                    {exec.node_executions.map(ne => (
                        <details className="wf-iter-card" key={ne.id} open={ne.status === "failed"}>
                            <summary>
                                {ne.node_name} ({ne.node_type}) · Iter {ne.iteration} · {ne.status}
                                {ne.model_used ? ` · ${ne.model_used}` : ""} · {ne.duration_ms ?? 0} ms
                            </summary>
                            {ne.error && <p className="ws-error">{ne.error}</p>}
                            <dl className="ws-metadata" style={{ marginTop: "10px" }}>
                                <div><dt>Provider / Model</dt><dd>{ne.provider_key || "—"} / {ne.model_used || "—"}</dd></div>
                                <div><dt>Retries / Credits</dt><dd>{ne.retry_count} retries · {ne.estimated_credits} cr</dd></div>
                            </dl>
                            <span className="eyebrow" style={{ marginTop: "10px" }}>INPUT DATA</span>
                            <pre className="ws-output wf-json-pre">{JSON.stringify(ne.input_data || {}, null, 2)}</pre>
                            <span className="eyebrow">OUTPUT DATA</span>
                            <pre className="ws-output wf-json-pre">
                                {typeof (ne.output_data || {}).output === "string"
                                    ? String((ne.output_data || {}).output)
                                    : JSON.stringify(ne.output_data || {}, null, 2)}
                            </pre>
                        </details>
                    ))}
                </div>
            </section>

            <section className="ws-card">
                <span className="eyebrow">EXECUTION LOGS ({exec.logs.length})</span>
                <ul className="wf-log-list">
                    {exec.logs.map(log => (
                        <li key={log.id} className={`wf-log-${log.level}`}>
                            <small>{new Date(log.created_at).toLocaleTimeString()}</small>
                            <span>{log.message}</span>
                        </li>
                    ))}
                </ul>
            </section>
        </>
    );
}
