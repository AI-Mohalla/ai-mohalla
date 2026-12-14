"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, Heading, Notice } from "../client";
import { Icon } from "../../components/ui-icon";
import { Badge, EmptyState, SkeletonLines, StatusIndicator } from "../../components/ui";

type HistoryItem = {
    id: string;
    kind: "chat_execution" | "chat_session" | "workflow_execution" | "single_run" | "experiment";
    title: string;
    subtitle: string;
    status: string;
    created_at: string;
    duration_ms: number | null;
    models_used: string[];
    credits_used: number;
    detail_url: string;
    workflow_id?: string | null;
};

const KIND_OPTIONS = [
    { id: "all", label: "All activity" },
    { id: "workflow_execution", label: "Workflows" },
    { id: "chat_execution", label: "Chat runs" },
    { id: "chat_session", label: "Chat sessions" },
    { id: "single_run", label: "Single runs" },
    { id: "experiment", label: "Experiment Labs" },
];

const KIND_BADGE: Record<string, string> = {
    workflow_execution: "Developer Workflow",
    chat_execution: "Chat Execution",
    chat_session: "Chat Session",
    single_run: "Single Run",
    experiment: "Experiment Labs",
};

export default function HistoryPage() {
    const [kind, setKind] = useState("all");
    const [status, setStatus] = useState("all");
    const [query, setQuery] = useState("");
    const [modelFilter, setModelFilter] = useState("");
    const [dateFrom, setDateFrom] = useState("");
    const [dateTo, setDateTo] = useState("");
    const [offset, setOffset] = useState(0);
    const limit = 20;

    const [items, setItems] = useState<HistoryItem[]>([]);
    const [total, setTotal] = useState(0);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const load = useCallback(async () => {
        setLoading(true);
        setError("");
        try {
            const params = new URLSearchParams({
                kind,
                status,
                limit: String(limit),
                offset: String(offset),
            });
            if (query.trim()) params.set("q", query.trim());
            if (modelFilter.trim()) params.set("model", modelFilter.trim());
            if (dateFrom) params.set("date_from", `${dateFrom}T00:00:00Z`);
            if (dateTo) params.set("date_to", `${dateTo}T23:59:59Z`);

            const res = await api<{ items: HistoryItem[]; total: number }>(`/history?${params.toString()}`);
            setItems(res.items);
            setTotal(res.total);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not load execution history.");
        } finally {
            setLoading(false);
        }
    }, [dateFrom, dateTo, kind, modelFilter, offset, query, status]);

    useEffect(() => {
        const timer = setTimeout(() => {
            void load();
        }, 120);
        return () => clearTimeout(timer);
    }, [load]);

    return (
        <>
            <Heading
                eyebrow="UNIFIED EXECUTION HISTORY"
                title="Every conversation, workflow run, and trace."
                description="Inspect past executions, models routed, durations, and credit consumption without re-running models."
            />

            <div className="ws-actions">
                <Link className="button small" href="/app"><Icon name="chat" />New chat</Link>
                <Link className="secondary-button" href="/app/workflows"><Icon name="workflow" />Developer Mode</Link>
                <Link className="secondary-button" href="/app/labs/new"><Icon name="labs" />New comparison</Link>
            </div>

            <section className="ws-card hist-filters" aria-label="Filter execution history">
                <div className="chat-priority-pills" role="group" aria-label="Execution type">
                    {KIND_OPTIONS.map(opt => (
                        <button
                            key={opt.id}
                            type="button"
                            aria-pressed={kind === opt.id}
                            onClick={() => {
                                setKind(opt.id);
                                setOffset(0);
                            }}
                        >
                            {opt.label}
                        </button>
                    ))}
                </div>

                <div className="hist-filter-inputs">
                    <input
                        aria-label="Search prompt or workflow"
                        placeholder="Search prompt, title, or workflow…"
                        value={query}
                        onChange={e => {
                            setQuery(e.target.value);
                            setOffset(0);
                        }}
                    />
                    <input
                        aria-label="Filter by model"
                        placeholder="Filter by model (e.g. gpt-4o, gemini)…"
                        value={modelFilter}
                        onChange={e => {
                            setModelFilter(e.target.value);
                            setOffset(0);
                        }}
                    />
                    <select
                        aria-label="Filter by status"
                        value={status}
                        onChange={e => {
                            setStatus(e.target.value);
                            setOffset(0);
                        }}
                    >
                        <option value="all">All statuses</option>
                        <option value="succeeded">Completed / Succeeded</option>
                        <option value="failed">Failed</option>
                        <option value="waiting_for_approval">Waiting for approval</option>
                        <option value="cancelled">Cancelled</option>
                    </select>
                    <input
                        type="date"
                        aria-label="From date"
                        value={dateFrom}
                        onChange={e => {
                            setDateFrom(e.target.value);
                            setOffset(0);
                        }}
                    />
                    <input
                        type="date"
                        aria-label="To date"
                        value={dateTo}
                        onChange={e => {
                            setDateTo(e.target.value);
                            setOffset(0);
                        }}
                    />
                </div>
            </section>

            <Notice error={error} />

            {loading ? (
                <div className="ws-list">
                    <SkeletonLines lines={3} />
                    <SkeletonLines lines={3} />
                </div>
            ) : items.length === 0 ? (
                <EmptyState
                    icon="history"
                    title="No matching executions found."
                    description="Try clearing filters or start a new task in Chat Mode or Developer Mode."
                    action={
                        <Link className="button small" href="/app">
                            <Icon name="chat" />Start in Chat Mode
                        </Link>
                    }
                />
            ) : (
                <div className="ws-list">
                    {items.map(item => (
                        <Link className="ws-card ws-history-row" href={item.detail_url} key={`${item.kind}-${item.id}`}>
                            <div className="hist-row-main">
                                <div className="hist-row-badges">
                                    <Badge tone="brand">{KIND_BADGE[item.kind] || item.kind}</Badge>
                                    <span className="ws-help" style={{ margin: 0 }}>
                                        {new Date(item.created_at).toLocaleString()}
                                    </span>
                                    {item.duration_ms !== null && (
                                        <span className="ws-help tabular" style={{ margin: 0 }}>
                                            · {item.duration_ms.toLocaleString()} ms
                                        </span>
                                    )}
                                    <span className="ws-help tabular" style={{ margin: 0 }}>
                                        · {item.credits_used} cr
                                    </span>
                                </div>
                                <h2>{item.title}</h2>
                                <p>{item.subtitle}</p>
                                {item.models_used.length > 0 && (
                                    <div className="chat-trace-chips" style={{ marginTop: "8px" }}>
                                        {item.models_used.map(m => (
                                            <span className="chat-chip" key={m}>{m}</span>
                                        ))}
                                    </div>
                                )}
                            </div>
                            <StatusIndicator value={item.status} />
                        </Link>
                    ))}
                </div>
            )}

            {total > limit && (
                <div className="ws-between" style={{ marginTop: "20px" }}>
                    <span className="ws-help tabular">
                        Showing {offset + 1}–{Math.min(offset + limit, total)} of {total}
                    </span>
                    <div className="ws-actions" style={{ margin: 0 }}>
                        <button
                            type="button"
                            className="secondary-button"
                            disabled={offset === 0}
                            onClick={() => setOffset(Math.max(0, offset - limit))}
                        >
                            Previous
                        </button>
                        <button
                            type="button"
                            className="secondary-button"
                            disabled={offset + limit >= total}
                            onClick={() => setOffset(offset + limit)}
                        >
                            Next
                        </button>
                    </div>
                </div>
            )}
        </>
    );
}
