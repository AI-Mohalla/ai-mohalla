import type { Edge, Node } from "@xyflow/react";

export type WorkflowNodeType =
    | "input"
    | "ai_agent"
    | "conditional"
    | "router"
    | "human_approval"
    | "tool"
    | "utility"
    | "output";

export type ModelOption = {
    id: string;
    name: string;
    provider_key: string;
    model_id: string;
    cost_tier: number;
    quality_tier: number;
    latency_tier: number;
    provider_configured?: boolean;
    credential_source?: string;
};

export type ApiNodeSpec = {
    node_key: string;
    node_type: WorkflowNodeType;
    name: string;
    config: Record<string, unknown>;
    input_mapping: Record<string, unknown>;
    output_mapping: Record<string, unknown>;
    position: { x: number; y: number };
};

export type ApiEdgeSpec = {
    edge_key: string;
    source_node_key: string;
    target_node_key: string;
    source_handle?: string | null;
    target_handle?: string | null;
    condition?: Record<string, unknown> | null;
    label?: string | null;
};

export type ApiGraph = {
    nodes: ApiNodeSpec[];
    edges: ApiEdgeSpec[];
    settings?: Record<string, unknown>;
};

export type WorkflowSummary = {
    id: string;
    name: string;
    description: string;
    version_number: number;
    node_count: number;
    updated_at: string;
};

export type WorkflowDetail = WorkflowSummary & {
    graph: ApiGraph;
    validation: {
        valid: boolean;
        issues: { level: string; node_key?: string | null; message: string }[];
        estimated_credits: number;
        estimated_min_credits: number;
        estimated_max_credits: number;
    };
    versions: { id: string; version_number: number; created_at: string }[];
};

export type NodeExecutionItem = {
    id: string;
    node_key: string;
    node_type: string;
    node_name: string;
    iteration: number;
    status: string;
    model_used: string | null;
    provider_key: string | null;
    input_data: Record<string, unknown> | null;
    output_data: Record<string, unknown> | null;
    error: string | null;
    tokens_in: number | null;
    tokens_out: number | null;
    estimated_credits: number;
    duration_ms: number | null;
    retry_count: number;
};

export type ExecutionLogItem = {
    id: string;
    node_key: string | null;
    level: string;
    message: string;
    created_at: string;
};

export type WorkflowExecutionDetail = {
    id: string;
    workflow_id: string;
    workflow_name: string;
    status: string;
    input_payload: Record<string, unknown>;
    output_payload: Record<string, unknown> | null;
    error: string | null;
    paused_node_key: string | null;
    estimated_credits: number;
    total_tokens_in: number;
    total_tokens_out: number;
    total_credits: number;
    duration_ms: number | null;
    node_executions: NodeExecutionItem[];
    logs: ExecutionLogItem[];
};

export type FlowNodeData = {
    node_type: WorkflowNodeType;
    name: string;
    config: Record<string, unknown>;
    input_mapping: Record<string, unknown>;
    output_mapping: Record<string, unknown>;
    execStatus?: string;
    execModel?: string | null;
    execDurationMs?: number | null;
    execIterations?: number;
};

export function apiGraphToFlow(graph: ApiGraph): {
    nodes: Node<FlowNodeData>[];
    edges: Edge[];
} {
    const nodes: Node<FlowNodeData>[] = graph.nodes.map(n => ({
        id: n.node_key,
        type: "mohalla",
        position: n.position || { x: 80, y: 120 },
        data: {
            node_type: n.node_type,
            name: n.name,
            config: n.config || {},
            input_mapping: n.input_mapping || {},
            output_mapping: n.output_mapping || {},
        },
    }));
    const edges: Edge[] = graph.edges.map(e => ({
        id: e.edge_key,
        source: e.source_node_key,
        target: e.target_node_key,
        sourceHandle: e.source_handle || undefined,
        targetHandle: e.target_handle || undefined,
        label: e.label || (e.source_handle === "true" ? "true" : e.source_handle === "false" ? "false" : undefined),
    }));
    return { nodes, edges };
}

export function flowToApiGraph(nodes: Node<FlowNodeData>[], edges: Edge[]): ApiGraph {
    return {
        nodes: nodes.map(n => ({
            node_key: n.id,
            node_type: n.data.node_type,
            name: n.data.name,
            config: n.data.config || {},
            input_mapping: n.data.input_mapping || {},
            output_mapping: n.data.output_mapping || {},
            position: { x: Math.round(n.position.x), y: Math.round(n.position.y) },
        })),
        edges: edges.map(e => ({
            edge_key: e.id,
            source_node_key: e.source,
            target_node_key: e.target,
            source_handle: e.sourceHandle || null,
            target_handle: e.targetHandle || null,
            label: typeof e.label === "string" ? e.label : null,
        })),
    };
}
