"use client";
import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { api, Notice } from "./client";
import { Icon, type IconName } from "../components/ui-icon";
import {
    Badge,
    ProviderLogo,
    SkeletonLines,
    StatusIndicator,
    useToast,
} from "../components/ui";

type ChatSessionSummary = {
    id: string;
    title: string;
    default_preference: string;
    created_at: string;
    updated_at: string;
};

type ExecutionStepTrace = {
    step_id: string;
    step_index: number;
    title: string;
    task_type: string;
    selected_model_id: string;
    selected_model_name: string;
    provider_key: string;
    model_identifier: string;
    credential_source?: string;
    selection_reason: string;
    fallback_used: boolean;
    fallback_from?: string | null;
    primary_error?: string | null;
    duration_ms: number;
    input_tokens: number | null;
    output_tokens: number | null;
    estimated_credits: number;
    is_mock: boolean;
    output_preview: string;
};

type ChatMessage = {
    id: string;
    session_id: string;
    role: "user" | "assistant" | string;
    content: string;
    preference: string;
    status: string;
    error: string | null;
    routing_decision: {
        task_type: string;
        complexity: string;
        confidence?: number;
        secondary_tasks?: string[];
        strategy: string;
        preference: string;
        selected_models: string[];
        primary_model: string | null;
        selection_reason: string;
        fallback_used: boolean;
    } | null;
    execution_trace: {
        strategy: string;
        steps: ExecutionStepTrace[];
        validation?: { passed: boolean; checks: { name: string; passed: boolean }[] };
        is_mock: boolean;
        total_duration_ms: number;
        total_tokens_in: number;
        total_tokens_out: number;
        estimated_credits: number;
    } | null;
    tokens_in: number | null;
    tokens_out: number | null;
    credits_used: number;
    latency_ms: number | null;
    created_at: string;
};

type ChatSessionDetail = ChatSessionSummary & {
    messages: ChatMessage[];
};

type ChatPlanEstimate = {
    task_type: string;
    complexity: string;
    strategy: string;
    steps: {
        title: string;
        task_type?: string;
        model_id?: string;
        model_name: string;
        provider_key?: string;
    }[];
    estimated_min_credits: number;
    estimated_max_credits: number;
    available_credits: number;
    sufficient_balance: boolean;
};

const PREFERENCES: { id: string; label: string; icon: IconName; hint: string }[] = [
    { id: "balanced", label: "Balanced", icon: "balanced", hint: "Balance quality, speed, and cost" },
    { id: "quality", label: "Quality", icon: "spark", hint: "Prioritize strongest reasoning & depth" },
    { id: "speed", label: "Speed", icon: "speed", hint: "Prioritize lowest latency" },
    { id: "cost", label: "Cost", icon: "cost", hint: "Prioritize most economical model" },
];

const CHAT_STARTERS: { title: string; tag: string; prompt: string; preference: string; icon: IconName }[] = [
    {
        title: "Plan a marriage portal",
        tag: "Multi-step",
        prompt: "Research how to build a marriage portal and provide a complete technical implementation plan.",
        preference: "balanced",
        icon: "workflow",
    },
    {
        title: "Explain an ML concept",
        tag: "Explain",
        prompt: "Explain how attention mechanisms in transformers work using an intuitive analogy and concrete example.",
        preference: "balanced",
        icon: "spark",
    },
    {
        title: "Implement rate limiting",
        tag: "Code",
        prompt: "Implement a thread-safe token bucket rate limiter in Python with clear edge-case handling.",
        preference: "quality",
        icon: "code",
    },
    {
        title: "Compare architectures",
        tag: "Summarize",
        prompt: "Summarize the key architectural trade-offs between monoliths and microservices in five bullet points.",
        preference: "speed",
        icon: "text",
    },
];

function CopyButton({ text }: { text: string }) {
    const [copied, setCopied] = useState(false);
    const { pushToast } = useToast();
    return (
        <button
            type="button"
            className="chat-copy-btn"
            onClick={async () => {
                try {
                    await navigator.clipboard.writeText(text);
                    setCopied(true);
                    pushToast("Copied response to clipboard.", "success");
                    setTimeout(() => setCopied(false), 1800);
                } catch {
                    pushToast("Select text manually to copy.", "error");
                }
            }}
        >
            <Icon name={copied ? "check" : "copy"} />
            <span>{copied ? "Copied" : "Copy"}</span>
        </button>
    );
}

function TraceInspector({ msg }: { msg: ChatMessage }) {
    const rd = msg.routing_decision;
    const tr = msg.execution_trace;
    if (!rd || !tr) return null;

    const modelSummary = rd.selected_models.length
        ? Array.from(new Set(rd.selected_models)).join(" → ")
        : "—";

    return (
        <div className="chat-trace-wrap">
            <div className="chat-trace-chips">
                <span className="chat-chip">
                    Task: <strong>{rd.task_type}</strong>
                </span>
                <span className="chat-chip">
                    Complexity: <strong>{rd.complexity}</strong>
                </span>
                <span className="chat-chip">
                    Plan: <strong>{rd.strategy === "multi_step" ? `${tr.steps.length}-step` : "Single-step"}</strong>
                </span>
                <span className="chat-chip">
                    Model{rd.selected_models.length > 1 ? "s" : ""}: <strong>{modelSummary}</strong>
                </span>
                <span className="chat-chip">
                    {tr.total_duration_ms.toLocaleString()} ms
                </span>
                <span className="chat-chip">
                    {msg.credits_used} cr{tr.is_mock ? " · mock" : ""}
                </span>
                {rd.fallback_used && (
                    <span className="chat-chip chat-chip-warn">Fallback activated</span>
                )}
            </div>

            <details className="chat-trace-details">
                <summary>Inspect routing decision &amp; step trace ({tr.steps.length})</summary>
                <div className="chat-trace-body">
                    <p className="chat-trace-reason">{rd.selection_reason}</p>
                    <dl className="ws-metadata">
                        <div>
                            <dt>Priority applied</dt>
                            <dd>{rd.preference}</dd>
                        </div>
                        <div>
                            <dt>Result validation</dt>
                            <dd>{tr.validation?.passed ? "Passed" : "Needs attention"}</dd>
                        </div>
                        <div>
                            <dt>Tokens (In / Out)</dt>
                            <dd className="tabular">
                                {tr.total_tokens_in.toLocaleString()} / {tr.total_tokens_out.toLocaleString()}
                            </dd>
                        </div>
                        <div>
                            <dt>Total execution duration</dt>
                            <dd className="tabular">{tr.total_duration_ms.toLocaleString()} ms</dd>
                        </div>
                    </dl>

                    <div className="chat-step-list">
                        {tr.steps.map(step => (
                            <article className="chat-step-card" key={step.step_id}>
                                <div className="ws-between">
                                    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                        <ProviderLogo provider={step.provider_key} />
                                        <div>
                                            <strong>Step {step.step_index}: {step.title}</strong>
                                            <div className="chat-step-model">
                                                {step.selected_model_name} (<code>{step.provider_key}/{step.model_identifier}</code>)
                                                {step.credential_source ? ` · ${step.credential_source.toUpperCase()}` : ""}
                                                {" · "}
                                                <span className="tabular">{step.duration_ms} ms</span>
                                                {step.fallback_used && step.fallback_from
                                                    ? ` · Fallback from ${step.fallback_from}`
                                                    : ""}
                                            </div>
                                        </div>
                                    </div>
                                    <Badge tone="brand">{step.task_type}</Badge>
                                </div>
                                <p className="ws-help">{step.selection_reason}</p>
                                {step.primary_error && (
                                    <p className="chat-step-warn">Primary attempt failed: {step.primary_error}</p>
                                )}
                                {tr.steps.length > 1 && step.output_preview && (
                                    <details className="chat-step-output">
                                        <summary>View intermediate output</summary>
                                        <pre className="ws-output">{step.output_preview}</pre>
                                    </details>
                                )}
                            </article>
                        ))}
                    </div>
                </div>
            </details>
        </div>
    );
}

export function ChatWorkspace() {
    const searchParams = useSearchParams();
    const initialSessionParam = searchParams.get("session");
    const { pushToast } = useToast();

    const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
    const [activeSession, setActiveSession] = useState<ChatSessionDetail | null>(null);
    const [messages, setMessages] = useState<ChatMessage[]>([]);
    const [input, setInput] = useState("");
    const [preference, setPreference] = useState<string>("balanced");
    const [loadingSessions, setLoadingSessions] = useState(true);
    const [loadingDetail, setLoadingDetail] = useState(false);
    const [sending, setSending] = useState(false);
    const [pendingUserPrompt, setPendingUserPrompt] = useState("");
    const [streamText, setStreamText] = useState("");
    const [streamStage, setStreamStage] = useState("");
    const [showPlanPreview, setShowPlanPreview] = useState(false);
    const [estimate, setEstimate] = useState<ChatPlanEstimate | null>(null);
    const [error, setError] = useState("");
    const [sidebarOpen, setSidebarOpen] = useState(false);

    const textareaRef = useRef<HTMLTextAreaElement>(null);
    const threadEndRef = useRef<HTMLDivElement>(null);
    const sessionsToggle = useRef<HTMLButtonElement>(null);
    const sessionsClose = useRef<HTMLButtonElement>(null);

    useEffect(() => {
        if (!sidebarOpen) return;
        sessionsClose.current?.focus();
        const desktop = window.matchMedia("(width > 1100px)");
        function closeOnDesktop() {
            if (desktop.matches) setSidebarOpen(false);
        }
        desktop.addEventListener("change", closeOnDesktop);
        return () => desktop.removeEventListener("change", closeOnDesktop);
    }, [sidebarOpen]);

    function closeSessions() {
        setSidebarOpen(false);
        sessionsToggle.current?.focus();
    }

    const loadSessions = useCallback(async () => {
        try {
            const list = await api<ChatSessionSummary[]>("/chat/sessions");
            setSessions(list);
            return list;
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not load chat sessions.");
            return [];
        } finally {
            setLoadingSessions(false);
        }
    }, []);

    const openSession = useCallback(async (sessionId: string) => {
        setLoadingDetail(true);
        setError("");
        try {
            const detail = await api<ChatSessionDetail>(`/chat/sessions/${sessionId}`);
            setActiveSession(detail);
            setMessages(detail.messages);
            setPreference(detail.default_preference || "balanced");
            if (sessionsClose.current?.getClientRects().length) sessionsToggle.current?.focus();
            setSidebarOpen(false);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not open conversation.");
        } finally {
            setLoadingDetail(false);
        }
    }, []);

    useEffect(() => {
        let active = true;
        async function init() {
            const list = await loadSessions();
            if (!active) return;

            let hasDraft = false;
            try {
                const raw = sessionStorage.getItem("mohalla-goal-draft");
                if (raw) {
                    const parsed = JSON.parse(raw) as { goal?: string; preference?: string };
                    if (parsed.goal) {
                        setInput(parsed.goal);
                        hasDraft = true;
                    }
                    if (parsed.preference && PREFERENCES.some(p => p.id === parsed.preference)) {
                        setPreference(parsed.preference);
                    }
                    sessionStorage.removeItem("mohalla-goal-draft");
                }
            } catch {}

            if (initialSessionParam) {
                await openSession(initialSessionParam);
            } else if (!hasDraft && list.length > 0 && list[0]) {
                await openSession(list[0].id);
            }
        }
        void init();
        return () => {
            active = false;
        };
    }, [initialSessionParam, loadSessions, openSession]);

    useEffect(() => {
        if (textareaRef.current) {
            textareaRef.current.style.height = "auto";
            textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 180)}px`;
        }
        const trimmed = input.trim();
        if (trimmed.length < 12) {
            setEstimate(null);
            return;
        }
        const timer = setTimeout(() => {
            api<ChatPlanEstimate>("/billing/estimate/chat", {
                method: "POST",
                body: JSON.stringify({ content: trimmed, preference }),
            })
                .then(setEstimate)
                .catch(() => {});
        }, 320);
        return () => clearTimeout(timer);
    }, [input, preference]);

    useEffect(() => {
        threadEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }, [messages.length, sending]);

    function startNewChat() {
        setActiveSession(null);
        setMessages([]);
        setError("");
        setSidebarOpen(false);
        textareaRef.current?.focus();
    }

    async function removeSession(sessionId: string) {
        try {
            await fetch(`/backend/v1/chat/sessions/${sessionId}`, {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
            });
            setSessions(prev => prev.filter(s => s.id !== sessionId));
            if (activeSession?.id === sessionId) {
                startNewChat();
            }
            pushToast("Conversation deleted.", "info");
        } catch {
            setError("Could not delete conversation.");
        }
    }

    async function handleSubmit(event: FormEvent) {
        event.preventDefault();
        const trimmed = input.trim();
        if (!trimmed || sending) return;

        setSending(true);
        setError("");
        setPendingUserPrompt(trimmed);
        setStreamText("");
        setStreamStage("Understanding task and selecting optimal route…");
        setInput("");

        try {
            let targetSessionId = activeSession?.id;
            if (!targetSessionId) {
                const created = await api<ChatSessionDetail>("/chat/sessions", {
                    method: "POST",
                    body: JSON.stringify({ default_preference: preference }),
                });
                targetSessionId = created.id;
                setActiveSession(created);
            }

            const response = await fetch(`/backend/v1/chat/sessions/${targetSessionId}/messages/stream`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ content: trimmed, preference }),
            });
            if (!response.ok || !response.body) {
                let detail = "Could not send message.";
                try {
                    const errJson = await response.json();
                    if (errJson?.detail) detail = String(errJson.detail);
                } catch {}
                throw new Error(detail);
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";
            let completedTurn: {
                session: ChatSessionSummary;
                user_message: ChatMessage;
                assistant_message: ChatMessage;
            } | null = null;

            const processBlock = (block: string) => {
                let eventName = "message";
                const dataLines: string[] = [];
                for (const line of block.split("\n")) {
                    if (line.startsWith("event:")) eventName = line.slice(6).trim();
                    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
                }
                if (!dataLines.length) return;
                const payload = JSON.parse(dataLines.join("\n"));
                if (eventName === "step_start") {
                    setStreamStage(
                        `Step ${payload.step_index}/${payload.total_steps}: ${payload.title} · ${payload.model_name}`,
                    );
                } else if (eventName === "delta") {
                    if (typeof payload.text === "string") {
                        setStreamText(prev => prev + payload.text);
                    }
                } else if (eventName === "error") {
                    throw new Error(String(payload.detail || "Execution error during streaming."));
                } else if (eventName === "done") {
                    completedTurn = payload;
                }
            };

            while (true) {
                const { value, done } = await reader.read();
                if (done) break;
                buffer += decoder.decode(value, { stream: true });
                const parts = buffer.split("\n\n");
                buffer = parts.pop() || "";
                for (const part of parts) {
                    if (part.trim()) processBlock(part);
                }
            }
            if (buffer.trim()) {
                processBlock(buffer);
            }

            if (!completedTurn) {
                throw new Error("Stream ended before completion.");
            }
            const turn = completedTurn as {
                session: ChatSessionSummary;
                user_message: ChatMessage;
                assistant_message: ChatMessage;
            };

            setActiveSession(prev => ({
                ...turn.session,
                messages: [...(prev?.messages || []), turn.user_message, turn.assistant_message],
            }));
            setMessages(prev => [...prev, turn.user_message, turn.assistant_message]);
            setSessions(prev => [
                turn.session,
                ...prev.filter(s => s.id !== turn.session.id),
            ]);
            window.dispatchEvent(new Event("mohalla-usage-updated"));
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not send message.");
            setInput(trimmed);
        } finally {
            setSending(false);
            setPendingUserPrompt("");
            setStreamText("");
            setStreamStage("");
        }
    }

    return (
        <div className="chat-shell">
            <aside
                id="chat-conversations"
                className={`chat-rail ${sidebarOpen ? "is-open" : ""}`}
                aria-label="Conversations"
                onKeyDown={event => {
                    if (event.key === "Escape" && sidebarOpen) closeSessions();
                }}
            >
                <div className="chat-rail-head">
                    <button type="button" className="button small chat-new-btn" onClick={startNewChat}>
                        <Icon name="plus" />New chat
                    </button>
                    <button
                        type="button"
                        className="secondary-button chat-rail-close"
                        ref={sessionsClose}
                        onClick={closeSessions}
                    >
                        Close
                    </button>
                </div>

                <div className="chat-rail-list">
                    {loadingSessions ? (
                        <SkeletonLines lines={4} />
                    ) : sessions.length === 0 ? (
                        <p className="ws-help" style={{ padding: "8px 6px" }}>
                            Your conversations will appear here automatically.
                        </p>
                    ) : (
                        sessions.map(item => (
                            <div
                                key={item.id}
                                className={`chat-rail-item ${activeSession?.id === item.id ? "is-active" : ""}`}
                            >
                                <button
                                    type="button"
                                    className="chat-rail-select"
                                    onClick={() => void openSession(item.id)}
                                >
                                    <strong>{item.title}</strong>
                                    <small>
                                        {item.default_preference} ·{" "}
                                        {new Date(item.updated_at).toLocaleDateString(undefined, {
                                            month: "short",
                                            day: "numeric",
                                        })}
                                    </small>
                                </button>
                                <button
                                    type="button"
                                    className="chat-rail-delete"
                                    aria-label={`Delete ${item.title}`}
                                    title="Delete conversation"
                                    onClick={() => void removeSession(item.id)}
                                >
                                    <Icon name="trash" />
                                </button>
                            </div>
                        ))
                    )}
                </div>

                <div className="chat-rail-foot">
                    <Link href="/app/history">
                        <Icon name="history" />All history &amp; runs
                    </Link>
                </div>
            </aside>

            <section className="chat-stage" aria-label="Chat workspace">
                <header className="chat-stage-bar">
                    <button
                        type="button"
                        className="secondary-button chat-sessions-toggle"
                        ref={sessionsToggle}
                        aria-controls="chat-conversations"
                        aria-expanded={sidebarOpen}
                        onClick={() => setSidebarOpen(v => !v)}
                    >
                        <Icon name="history" />Chats ({sessions.length})
                    </button>
                    <div className="chat-stage-title">
                        <span className="eyebrow">CHAT MODE · AUTOMATIC AI ORCHESTRATION</span>
                        <strong>{activeSession?.title || "New conversation"}</strong>
                    </div>
                    <Link className="secondary-button" href="/app/workflows">
                        <Icon name="workflow" />Developer Mode
                    </Link>
                </header>

                <div className="chat-messages">
                    {loadingDetail ? (
                        <div style={{ maxWidth: 760, margin: "24px auto" }}>
                            <SkeletonLines lines={5} />
                        </div>
                    ) : messages.length === 0 && !sending ? (
                        <div className="chat-empty">
                            <span className="welcome-symbol"><Icon name="spark" /></span>
                            <h1>Tell AI Mohalla what you want to accomplish.</h1>
                            <p>
                                Describe your goal and select a priority. Mohalla classifies complexity, chooses specialized models, and orchestrates multi-step execution automatically.
                            </p>
                            <div className="chat-starters">
                                {CHAT_STARTERS.map(s => (
                                    <button
                                        key={s.title}
                                        type="button"
                                        className="chat-starter-card"
                                        onClick={() => {
                                            setInput(s.prompt);
                                            setPreference(s.preference);
                                            textareaRef.current?.focus();
                                        }}
                                    >
                                        <div className="ws-between">
                                            <Icon name={s.icon} />
                                            <Badge tone="brand">{s.tag}</Badge>
                                        </div>
                                        <strong>{s.title}</strong>
                                        <span>{s.prompt}</span>
                                    </button>
                                ))}
                            </div>
                        </div>
                    ) : (
                        <div className="chat-thread">
                            {messages.map(msg =>
                                msg.role === "user" ? (
                                    <div className="chat-msg chat-msg-user" key={msg.id}>
                                        <span className="thread-speaker">You</span>
                                        <div className="chat-bubble-user">{msg.content}</div>
                                    </div>
                                ) : (
                                    <article className="chat-msg chat-msg-assistant" key={msg.id}>
                                        <div className="ws-between">
                                            <div className="thread-response-heading">
                                                <span className="welcome-symbol"><Icon name="spark" /></span>
                                                <h2>AI Mohalla</h2>
                                                <StatusIndicator value={msg.status} />
                                            </div>
                                            {msg.content && <CopyButton text={msg.content} />}
                                        </div>
                                        {msg.execution_trace?.is_mock && (
                                            <p className="demo-notice">
                                                Sandbox mock response · no external provider credentials consumed ·{" "}
                                                <Link href="/app/settings">Connect API keys or Ollama →</Link>
                                            </p>
                                        )}
                                        <Notice error={msg.error || ""} />
                                        {msg.content && <pre className="ws-output">{msg.content}</pre>}
                                        <TraceInspector msg={msg} />
                                    </article>
                                )
                            )}

                            {sending && (
                                <>
                                    <div className="chat-msg chat-msg-user">
                                        <span className="thread-speaker">You</span>
                                        <div className="chat-bubble-user">{pendingUserPrompt}</div>
                                    </div>
                                    <div className="chat-msg chat-msg-assistant">
                                        <div className="task-working" role="status">
                                            <span className="thinking-dots" aria-hidden="true"><i /><i /><i /></span>
                                            <span>{streamStage || "Classifying task, planning steps, and executing routed models…"}</span>
                                        </div>
                                        {streamText && <pre className="ws-output">{streamText}</pre>}
                                    </div>
                                </>
                            )}
                            <div ref={threadEndRef} />
                        </div>
                    )}
                </div>

                <div className="chat-composer-dock">
                    <Notice error={error} />
                    {estimate && (
                        <div className="chat-plan-card" role="status" aria-live="polite">
                            <div className="chat-plan-header">
                                <div className="chat-plan-summary">
                                    <Badge tone="brand">PROPOSED PLAN</Badge>
                                    <span>
                                        <strong>{estimate.task_type}</strong> · {estimate.complexity} ·{" "}
                                        {estimate.strategy === "multi_step"
                                            ? `${estimate.steps.length} sequential steps`
                                            : "Direct route"}{" "}
                                        ({estimate.steps.map(s => s.model_name).join(" → ")})
                                    </span>
                                </div>
                                <div className="chat-plan-controls">
                                    <span>
                                        Est.{" "}
                                        <strong>
                                            {estimate.estimated_min_credits === estimate.estimated_max_credits
                                                ? `${estimate.estimated_min_credits}`
                                                : `${estimate.estimated_min_credits}–${estimate.estimated_max_credits}`}{" "}
                                            cr
                                        </strong>
                                    </span>
                                    {!estimate.sufficient_balance && (
                                        <Badge tone="error">
                                            <Link href="/app/billing">Low balance ({estimate.available_credits} cr)</Link>
                                        </Badge>
                                    )}
                                    <button
                                        type="button"
                                        className="chat-estimate-toggle"
                                        aria-expanded={showPlanPreview}
                                        onClick={() => setShowPlanPreview(v => !v)}
                                    >
                                        {showPlanPreview ? "Hide plan" : `Preview steps (${estimate.steps.length})`}
                                    </button>
                                </div>
                            </div>
                            {showPlanPreview && (
                                <ol className="chat-plan-steps">
                                    {estimate.steps.map((step, idx) => (
                                        <li className="chat-plan-step" key={`${step.title}-${idx}`}>
                                            <strong>{idx + 1}. {step.title}</strong>
                                            <span>{step.model_name}</span>
                                        </li>
                                    ))}
                                </ol>
                            )}
                        </div>
                    )}
                    <form className="task-composer" onSubmit={handleSubmit}>
                        <label className="sr-only" htmlFor="chat-goal-input">
                            Describe what you want to accomplish
                        </label>
                        <textarea
                            ref={textareaRef}
                            id="chat-goal-input"
                            rows={2}
                            maxLength={20000}
                            disabled={sending}
                            value={input}
                            onChange={e => setInput(e.target.value)}
                            placeholder="Describe your goal, question, or multi-step objective…"
                            onKeyDown={e => {
                                if (
                                    e.key === "Enter" &&
                                    !e.shiftKey &&
                                    !e.nativeEvent.isComposing &&
                                    !window.matchMedia("(pointer: coarse)").matches
                                ) {
                                    e.preventDefault();
                                    e.currentTarget.form?.requestSubmit();
                                }
                            }}
                        />
                        <div className="task-composer-bottom">
                            <div className="chat-priority-pills" role="group" aria-label="Routing priority">
                                {PREFERENCES.map(p => (
                                    <button
                                        key={p.id}
                                        type="button"
                                        title={p.hint}
                                        aria-pressed={preference === p.id}
                                        onClick={() => setPreference(p.id)}
                                    >
                                        <Icon name={p.icon} />
                                        {p.label}
                                    </button>
                                ))}
                            </div>
                            <button
                                className="task-send"
                                type="submit"
                                disabled={sending || !input.trim()}
                                aria-label="Send message"
                            >
                                <Icon name="send" />
                            </button>
                        </div>
                    </form>
                </div>
            </section>
        </div>
    );
}
