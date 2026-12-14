"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
    Background,
    Controls,
    Handle,
    MiniMap,
    Position,
    ReactFlow,
    type Node,
    type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api, Heading, Notice } from "../../client";
import { Icon } from "../../../components/ui-icon";
import { Badge, ProviderLogo, SkeletonLines, useToast } from "../../../components/ui";
import { apiGraphToFlow, type ApiGraph, type FlowNodeData } from "../../workflows/types";

type TemplateDetail = {
    id: string;
    slug: string;
    name: string;
    description: string;
    category: string;
    use_case: string;
    complexity: string;
    version: number;
    visibility: string;
    required_inputs: { name: string; type: string; description: string; default_value: string }[];
    recommended_models: { node_name: string; role: string; model_registry_id: string; provider_key: string; model_id: string }[];
    expected_output: string;
    node_count: number;
    graph: ApiGraph;
    validation: {
        valid: boolean;
        estimated_credits: number;
        estimated_min_credits: number;
        estimated_max_credits: number;
    };
};

function PreviewNode({ data }: NodeProps<Node<FlowNodeData>>) {
    const tone =
        data.node_type === "input" || data.node_type === "output"
            ? "sage"
            : data.node_type === "ai_agent"
            ? "olive"
            : data.node_type === "conditional"
            ? "peach"
            : "lavender";
    return (
        <div className={`wf-node wf-node-${tone}`}>
            {data.node_type !== "input" && <Handle type="target" position={Position.Left} className="wf-handle" />}
            <div className="wf-node-head">
                <span className="wf-node-cat">{data.node_type.replace("_", " ").toUpperCase()}</span>
            </div>
            <strong>{data.name}</strong>
            {data.node_type === "ai_agent" && (
                <span className="wf-node-role">
                    {String(data.config.role || "Agent")} · {String(data.config.model_id || "")}
                </span>
            )}
            {data.node_type !== "output" && <Handle type="source" position={Position.Right} className="wf-handle" />}
        </div>
    );
}

const previewNodeTypes = { mohalla: PreviewNode };

export default function TemplatePreviewPage() {
    const params = useParams<{ slug: string }>();
    const router = useRouter();
    const slug = params.slug;

    const [tpl, setTpl] = useState<TemplateDetail | null>(null);
    const [loading, setLoading] = useState(true);
    const [importing, setImporting] = useState(false);
    const [error, setError] = useState("");
    const { pushToast } = useToast();

    useEffect(() => {
        if (!slug) return;
        api<TemplateDetail>(`/workflows/templates/${slug}`)
            .then(setTpl)
            .catch(err => setError(err instanceof Error ? err.message : "Template not found."))
            .finally(() => setLoading(false));
    }, [slug]);

    async function handleImport() {
        if (!tpl) return;
        setImporting(true);
        setError("");
        try {
            const wf = await api<{ id: string }>(`/workflows/templates/${tpl.slug}/import`, {
                method: "POST",
                body: "{}",
            });
            pushToast(`Imported "${tpl.name}" into Developer Mode.`, "success");
            router.push(`/app/workflows?id=${wf.id}`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not import template.");
            setImporting(false);
        }
    }

    if (loading) return <SkeletonLines lines={6} />;
    if (!tpl) return <Notice error={error || "Template not found."} />;

    const flow = apiGraphToFlow(tpl.graph);

    return (
        <>
            <div className="ws-between">
                <Link className="secondary-button" href="/app/templates">
                    Back to Templates
                </Link>
                <button type="button" className="button" disabled={importing} onClick={() => void handleImport()}>
                    <Icon name="workflow" />{importing ? "Importing…" : "Import into Developer Mode"}
                </button>
            </div>

            <div style={{ marginTop: "20px" }}>
                <Heading
                    eyebrow={`${tpl.category.toUpperCase()} · ${tpl.complexity.toUpperCase()} COMPLEXITY · v${tpl.version}`}
                    title={tpl.name}
                    description={tpl.description}
                />
            </div>
            <Notice error={error} />

            <section className="ws-card">
                <span className="eyebrow">WORKFLOW ARCHITECTURE PREVIEW</span>
                <h2>Visual Node Graph ({tpl.node_count} nodes)</h2>
                <div className="wf-preview-canvas">
                    <ReactFlow
                        nodes={flow.nodes}
                        edges={flow.edges}
                        nodeTypes={previewNodeTypes}
                        fitView
                        nodesDraggable={false}
                        nodesConnectable={false}
                        elementsSelectable={false}
                    >
                        <Background gap={20} size={1} />
                        <Controls showInteractive={false} />
                        <MiniMap />
                    </ReactFlow>
                </div>
            </section>

            <div className="billing-grid">
                <section className="ws-card">
                    <span className="eyebrow">OVERVIEW &amp; CREDITS</span>
                    <h2>Specifications</h2>
                    <dl className="ws-metadata">
                        <div><dt>Use case</dt><dd>{tpl.use_case}</dd></div>
                        <div><dt>Expected output</dt><dd>{tpl.expected_output}</dd></div>
                        <div>
                            <dt>Indicative credit estimate</dt>
                            <dd>
                                ~{tpl.validation.estimated_min_credits === tpl.validation.estimated_max_credits
                                    ? `${tpl.validation.estimated_credits}`
                                    : `${tpl.validation.estimated_min_credits}–${tpl.validation.estimated_max_credits}`} credits per run
                            </dd>
                        </div>
                        <div><dt>Visibility</dt><dd>{tpl.visibility}</dd></div>
                    </dl>
                </section>

                <section className="ws-card">
                    <span className="eyebrow">REQUIRED INPUTS</span>
                    <h2>Input Schema</h2>
                    {tpl.required_inputs.map(inp => (
                        <div key={inp.name} className="tpl-input-row">
                            <strong><code>{inp.name}</code> ({inp.type})</strong>
                            <p className="ws-help">{inp.description}</p>
                            {inp.default_value && <pre className="wf-json-pre">{inp.default_value}</pre>}
                        </div>
                    ))}
                </section>
            </div>

            <section className="ws-card">
                <span className="eyebrow">EXECUTION STAGES</span>
                <h2>Nodes &amp; Agent Configurations</h2>
                <div className="tpl-stage-list">
                    {tpl.graph.nodes.map((node, idx) => (
                        <article className="chat-step-card" key={node.node_key}>
                            <div className="ws-between">
                                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                    {node.node_type === "ai_agent" && (
                                        <ProviderLogo provider={String(node.config.provider_key || "")} />
                                    )}
                                    <strong>{idx + 1}. {node.name}</strong>
                                </div>
                                <Badge tone="brand">{node.node_type.replace("_", " ")}</Badge>
                            </div>
                            {node.node_type === "ai_agent" && (
                                <p className="chat-step-model">
                                    Role: {String(node.config.role || "Agent")} · Model: <code>{String(node.config.provider_key || "")}/{String(node.config.model_id || "")}</code>
                                </p>
                            )}
                            {Boolean(node.config.system_instructions) && (
                                <p className="ws-help">{String(node.config.system_instructions)}</p>
                            )}
                        </article>
                    ))}
                </div>
            </section>
        </>
    );
}
