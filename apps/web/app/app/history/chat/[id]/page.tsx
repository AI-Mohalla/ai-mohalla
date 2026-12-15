"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api, Heading, Notice } from "../../../client";
import { Icon } from "../../../../components/ui-icon";
import { ResponseMarkdown } from "../../../../components/response-markdown";
import { Badge, ProviderLogo, SkeletonLines, StatusIndicator } from "../../../../components/ui";

type ChatExecutionDetail = {
    id: string;
    session_id: string;
    session_title: string;
    request_prompt: string;
    response: string;
    preference: string;
    status: string;
    error: string | null;
    routing_decision: {
        task_type: string;
        complexity: string;
        strategy: string;
        preference: string;
        selected_models: string[];
        primary_model: string | null;
        selection_reason: string;
        fallback_used: boolean;
    } | null;
    execution_trace: {
        strategy: string;
        is_mock: boolean;
        total_duration_ms: number;
        total_tokens_in: number;
        total_tokens_out: number;
        estimated_credits: number;
        steps: {
            step_id: string;
            step_index: number;
            title: string;
            task_type: string;
            selected_model_name: string;
            provider_key: string;
            model_identifier: string;
            selection_reason: string;
            fallback_used: boolean;
            duration_ms: number;
            estimated_credits: number;
            output_preview: string;
        }[];
    } | null;
    tokens_in: number | null;
    tokens_out: number | null;
    credits_used: number;
    latency_ms: number | null;
    created_at: string;
};

export default function ChatExecutionDetailPage() {
    const params = useParams<{ id: string }>();
    const [detail, setDetail] = useState<ChatExecutionDetail | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        if (!params.id) return;
        api<ChatExecutionDetail>(`/history/chat-executions/${params.id}`)
            .then(setDetail)
            .catch(err => setError(err instanceof Error ? err.message : "Could not load chat execution."))
            .finally(() => setLoading(false));
    }, [params.id]);

    if (loading) return <SkeletonLines lines={5} />;
    if (!detail) return <Notice error={error || "Chat execution not found."} />;

    const rd = detail.routing_decision;
    const tr = detail.execution_trace;

    return (
        <>
            <div className="ws-between">
                <Link className="secondary-button" href="/app/history">
                    <Icon name="history" />Back to History
                </Link>
                <div className="ws-actions" style={{ margin: 0 }}>
                    <StatusIndicator value={detail.status} />
                    <Link className="button small" href={`/app?session=${detail.session_id}`}>
                        <Icon name="chat" />Continue in Chat Mode
                    </Link>
                </div>
            </div>

            <div style={{ marginTop: "18px" }}>
                <Heading
                    eyebrow={`CHAT EXECUTION · ${detail.session_title}`}
                    title={detail.request_prompt || "Chat response"}
                    description={rd?.selection_reason || "Automatic AI orchestration execution record."}
                />
            </div>

            <Notice error={detail.error || ""} />

            <section className="ws-card">
                <dl className="ws-metadata">
                    <div><dt>Task classification</dt><dd>{rd?.task_type || "—"} ({rd?.complexity || "—"})</dd></div>
                    <div><dt>Strategy &amp; priority</dt><dd>{rd?.strategy || "—"} · {detail.preference}</dd></div>
                    <div><dt>Models used</dt><dd>{rd?.selected_models.join(" → ") || "—"}</dd></div>
                    <div><dt>Duration</dt><dd>{detail.latency_ms ?? 0} ms</dd></div>
                    <div><dt>Tokens (In / Out)</dt><dd>{detail.tokens_in ?? 0} / {detail.tokens_out ?? 0}</dd></div>
                    <div><dt>Credits consumed</dt><dd>{detail.credits_used} cr {tr?.is_mock ? "(mock mode)" : ""}</dd></div>
                </dl>
            </section>

            <section className="ws-card">
                <span className="eyebrow">FINAL RESPONSE</span>
                {tr?.is_mock && <p className="demo-notice">Demo mode · simulated orchestration in mock provider mode</p>}
                {detail.response && <ResponseMarkdown content={detail.response} />}
            </section>

            {tr && tr.steps.length > 0 && (
                <section className="ws-card">
                    <span className="eyebrow">STRUCTURED EXECUTION STEPS ({tr.steps.length})</span>
                    <h2>Step-by-Step Orchestration</h2>
                    <div className="tpl-stage-list">
                        {tr.steps.map(step => (
                            <article className="chat-step-card" key={step.step_id}>
                                <div className="ws-between">
                                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                        <ProviderLogo provider={step.provider_key} />
                                        <div>
                                            <strong>Step {step.step_index}: {step.title}</strong>
                                            <div className="chat-step-model">
                                                {step.selected_model_name} (<code>{step.provider_key}/{step.model_identifier}</code>) · {step.duration_ms} ms · {step.estimated_credits} cr
                                            </div>
                                        </div>
                                    </div>
                                    <Badge tone="brand">{step.task_type}</Badge>
                                </div>
                                <p className="ws-help">{step.selection_reason}</p>
                                {step.output_preview && (
                                    <pre className="ws-output wf-json-pre">{step.output_preview}</pre>
                                )}
                            </article>
                        ))}
                    </div>
                </section>
            )}
        </>
    );
}
