"use client";
import { useEffect, useState, useRef, FormEvent } from "react";
import Link from "next/link";
export type Execution = {
    id: string;
    ordinal: number;
    status: string;
    output: string;
    error: string | null;
    configuration: {
        capability: {
            name: string;
            model_id: string;
            provider_key: string;
        };
        mode: string;
        prompt: string;
        repetition?: number;
        candidate_index?: number;
        max_output_tokens: number;
    };
    metadata: {
        is_mock?: boolean;
        adapter?: string;
        latency_ms?: number;
        reported_model_id?: string;
        usage?: {
            input_tokens: number | null;
            output_tokens: number | null;
            total_tokens: number | null;
        };
    };
    assessments: {
        id: string;
        kind: string;
        value: {
            rating?: string;
            notes?: string;
            passed?: boolean;
            missing?: string[];
        };
        version: string;
        created_at: string;
    }[];
};
type Run = {
    run_id: string;
    goal: string;
    preference: string;
    status: string;
    output: string;
    error: string | null;
    created_at: string;
    execution: Execution | null;
    trace: {
        selection_reason: string;
        cost_tier: number;
    } | null;
};
type Candidate = {
    id: string;
    name: string;
    model: string;
    provider: string;
    mode: string;
};
type Config = {
    capability_id: string;
    instructions: string;
};
type Comparison = {
    id: string;
    goal: string;
    status: string;
    created_at: string;
    deadline: string;
    cancel_requested: boolean;
    config: {
        candidates: Config[];
        repetitions: number;
        max_output_tokens: number;
        mode: string;
    };
    executions: Execution[];
};
export function save(key: string, value: unknown) { try {
    sessionStorage.setItem(key, JSON.stringify(value));
}
catch { } }
export function read<T>(key: string): T | null { try {
    return JSON.parse(sessionStorage.getItem(key) || "null");
}
catch {
    return null;
} }
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
    const r = await fetch(`/backend/v1${path}`, { ...init, cache: "no-store", headers: { "Content-Type": "application/json", ...init?.headers } });
    if (r.status === 401) {
        window.location.assign(`/login?next=${encodeURIComponent(location.pathname)}`);
        throw new Error("Please sign in to continue.");
    }
    const data = await r.json().catch(() => ({}));
    if (!r.ok) {
        const e = new Error(typeof data.detail === "string" ? data.detail : data.detail?.message || "Your request could not be completed. Check your connection or settings.") as Error & {
            runId?: string;
        };
        e.runId = data.detail?.run_id;
        throw e;
    }
    return data as T;
}
function message(e: unknown) { return e instanceof Error ? e.message : "Something went wrong. Your saved work is still available."; }
export function Status({ value }: {
    value: string;
}) { return <span className={`ws-status status-${value}`}>{value.replaceAll("_", " ")}</span>; }
export function Notice({ error }: {
    error: string;
}) { return error ? <p className="ws-error" role="alert">{error}</p> : null; }
export function Heading({ eyebrow, title, description }: {
    eyebrow: string;
    title: string;
    description: string;
}) { return <header className="ws-heading"><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></header>; }
function Copy({ text }: {
    text: string;
}) { const [feedback, setFeedback] = useState(""); return <span className="ws-copy"><button className="secondary-button" onClick={async () => { try {
    await navigator.clipboard.writeText(text);
    setFeedback("Copied");
}
catch {
    setFeedback("Select the text to copy it.");
} }}>Copy answer</button><span role="status">{feedback}</span></span>; }
function Metadata({ execution }: {
    execution: Execution | null;
}) { if (!execution)
    return <p>Execution metadata was not recorded for this older task.</p>; const { configuration: c, metadata: m } = execution; return <dl className="ws-metadata"><div><dt>Model requested</dt><dd>{c.capability.model_id}</dd></div><div><dt>Model reported</dt><dd>{m.reported_model_id || "Not reported"}</dd></div><div><dt>Provider / adapter</dt><dd>{c.capability.provider_key} / {m.adapter || "Not recorded"}</dd></div><div><dt>Execution time</dt><dd>{m.latency_ms === undefined ? "Not recorded" : `${m.latency_ms.toLocaleString()} ms`}</dd></div><div><dt>Input tokens</dt><dd>{m.usage?.input_tokens ?? "Unknown"}</dd></div><div><dt>Output tokens</dt><dd>{m.usage?.output_tokens ?? "Unknown"}</dd></div><div><dt>Output limit</dt><dd>{c.max_output_tokens} tokens</dd></div></dl>; }
const preferences = ["balanced", "quality", "speed", "cost"];
export function NewTask() {
    const [goal, setGoal] = useState("");
    const [preference, setPreference] = useState("balanced");
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [uncertain, setUncertain] = useState(false);
    const [runId, setRunId] = useState("");
    const pending = useRef(false);
    const key = useRef("");
    useEffect(() => { const draft = read<{
        goal: string;
        preference: string;
        key?: string;
    }>("mohalla-goal-draft"); if (draft) {
        setGoal(draft.goal || "");
        setPreference(preferences.includes(draft.preference) ? draft.preference : "balanced");
        key.current = draft.key || "";
    } }, []);
    function edit(value: string, p = preference) { key.current = ""; setGoal(value); setPreference(p); setUncertain(false); setRunId(""); save("mohalla-goal-draft", { goal: value, preference: p }); }
    async function submit(event: FormEvent) { event.preventDefault(); if (pending.current || !goal.trim())
        return; pending.current = true; setBusy(true); setError(""); key.current = key.current || crypto.randomUUID(); save("mohalla-goal-draft", { goal, preference, key: key.current }); try {
        const result = await api<Run>("/runs", { method: "POST", headers: { "Idempotency-Key": key.current }, body: JSON.stringify({ goal, preference }) });
        sessionStorage.removeItem("mohalla-goal-draft");
        location.assign(`/app/tasks/${result.run_id}`);
    }
    catch (e) {
        setError(message(e));
        setUncertain(true);
        setRunId((e as Error & {
            runId?: string;
        }).runId || "");
    }
    finally {
        pending.current = false;
        setBusy(false);
    } }
    return <><Heading eyebrow="YOUR WORKSPACE" title="What would you like to do?" description="Start with your goal. Mohalla handles the selection."/><form className="ws-card ws-compose" onSubmit={submit} aria-busy={busy}><label htmlFor="task-goal">Your goal</label><textarea id="task-goal" maxLength={20000} required rows={8} placeholder="Explain an idea, work through a problem, or turn your notes into something useful…" value={goal} disabled={busy} onChange={e => edit(e.target.value)}/><div className="ws-between"><small>{goal.length.toLocaleString()} / 20,000 characters</small><span className="ws-muted">Text tasks · one answer</span></div><fieldset disabled={busy}><legend>What matters most?</legend><div className="preferences">{preferences.map(p => <button key={p} type="button" aria-pressed={preference === p} onClick={() => edit(goal, p)}>{p[0].toUpperCase() + p.slice(1)}</button>)}</div></fieldset><p className="ws-help">Priorities guide a configured routing policy. Cost is a relative tier, not a price quote.</p><Notice error={error}/><div className="ws-actions"><button className="button" disabled={busy || !goal.trim()}>{busy ? "Working on your task…" : uncertain ? "Check saved status" : "Ask Mohalla"}</button>{runId && <Link className="secondary-button" href={`/app/tasks/${runId}`}>Open saved task</Link>}</div>{uncertain && <p className="ws-help">Checking uses the same request identity. It will not intentionally submit a second copy.</p>}<p role="status">{busy ? "Your task is running. Keep this page open; completed work will appear in history." : ""}</p></form><div className="ws-starters">{["Explain a complex idea using a simple analogy.", "Summarize these notes into three key takeaways:\n\n", "Help me draft a clear, concise message:\n\n"].map((text, i) => <button className="ws-card" key={text} disabled={busy} onClick={() => { edit(text); document.getElementById("task-goal")?.focus(); }}><span className="eyebrow">0{i + 1}</span><strong>{["Understand something", "Find the essentials", "Find the right words"][i]}</strong><span>Use this starting point →</span></button>)}</div></>;
}
export function History({ labs = false }: {
    labs?: boolean;
}) { const [rows, setRows] = useState<{
    id?: string;
    run_id?: string;
    goal: string;
    status: string;
    created_at: string;
    preview?: string;
}[]>([]); const [cursor, setCursor] = useState<string | null>(null); const [busy, setBusy] = useState(true); const [error, setError] = useState(""); async function load(next?: string) { setBusy(true); setError(""); try {
    const data = await api<{
        items: typeof rows;
        next_cursor: string | null;
    }>(`${labs ? "/labs" : "/runs"}${next ? `?cursor=${encodeURIComponent(next)}` : ""}`);
    setRows(old => next ? [...old, ...data.items] : data.items);
    setCursor(data.next_cursor);
}
catch (e) {
    setError(message(e));
}
finally {
    setBusy(false);
} } useEffect(() => { void load(); }, [labs]); return <><Heading eyebrow={labs ? "EXPERIMENT LABS" : "YOUR TASKS"} title={labs ? "A little room to experiment." : "Pick up where you left off."} description={labs ? "Compare explicit configurations. Keep the results, including what didn’t work." : "Your saved answers and execution details, all in one place."}/><div className="ws-actions"><Link className="button" href={labs ? "/app/labs/new" : "/app"}>{labs ? "New comparison" : "New task"}</Link></div><Notice error={error}/>{error && <button className="secondary-button" onClick={() => load()}>Reload</button>}{!busy && !error && !rows.length && <div className="ws-card ws-empty"><h2>{labs ? "Your first comparison starts here." : "A fresh page for your ideas."}</h2><p>{labs ? "Choose two configurations and see how they approach the same task." : "Start a task and its answer will be saved here automatically."}</p></div>}<div className="ws-list">{rows.map(row => <Link className="ws-card ws-history-row" href={labs ? `/app/labs/${row.id}` : `/app/tasks/${row.run_id}`} key={row.id || row.run_id}><div><h2>{row.goal.slice(0, 100)}</h2><p>{row.preview?.slice(0, 150) || new Date(row.created_at).toLocaleString()}</p></div><Status value={row.status}/></Link>)}</div>{busy && <p role="status">Loading saved work…</p>}{cursor && !busy && <button className="secondary-button" onClick={() => load(cursor)}>Load more</button>}</>; }
export function TaskDetail({ id }: {
    id: string;
}) { const [run, setRun] = useState<Run | null>(null); const [error, setError] = useState(""); async function load() { try {
    setRun(await api<Run>(`/runs/${id}`));
    setError("");
}
catch (e) {
    setError(message(e));
} } useEffect(() => { void load(); }, [id]); useEffect(() => { if (run?.status !== "running")
    return; const timer = setInterval(load, 3000); return () => clearInterval(timer); }, [run?.status]); if (!run)
    return <><Notice error={error}/><p role="status">{error ? "Task unavailable." : "Loading your task…"}</p></>; return <><Heading eyebrow="SAVED TASK" title="Your answer, kept here." description={new Date(run.created_at).toLocaleString()}/><div className="ws-card"><div className="ws-between"><h2>Your goal</h2><Status value={run.execution?.status || run.status}/></div><p className="ws-goal">{run.goal}</p></div><Notice error={error || run.error || ""}/>{run.execution?.configuration.mode === "mock" && <p className="demo-notice">Demo execution · this answer did not use a live model.</p>}{run.status === "running" && <p role="status">The task has not reported a final outcome yet. This page checks its saved status.</p>}{run.output && <section className="ws-card"><div className="ws-between"><h2>Answer</h2><Copy text={run.output}/></div><pre className="ws-output">{run.output}</pre></section>}<details className="ws-card ws-details"><summary>Behind the answer</summary><p>{run.trace?.selection_reason || "Selection details were not recorded."}</p><Metadata execution={run.execution}/>{run.trace && <p>Relative cost tier {run.trace.cost_tier} / 3 · configured metadata, not a bill.</p>}</details><div className="ws-actions"><Link className="button" href="/app">New task</Link><button className="secondary-button" onClick={() => { save("mohalla-labs-draft", { goal: run.goal }); location.assign("/app/labs/new"); }}>Compare this task</button><button className="secondary-button" onClick={load}>Check saved status</button></div><p className="ws-help">Comparing opens a review screen. No additional calls are made until you start.</p></>; }
export function NewComparison() {
    const [goal, setGoal] = useState("");
    const [options, setOptions] = useState<Candidate[]>([]);
    const [configs, setConfigs] = useState<Config[]>([{ capability_id: "", instructions: "" }, { capability_id: "", instructions: "" }]);
    const [repetitions, setRepetitions] = useState(1);
    const [tokens, setTokens] = useState(2048);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [mode, setMode] = useState("");
    const pending = useRef(false);
    useEffect(() => { const d = read<{
        goal?: string;
        candidates?: Config[];
        repetitions?: number;
        max_output_tokens?: number;
    }>("mohalla-labs-draft"); if (d) {
        setGoal(d.goal || "");
        if (d.candidates)
            setConfigs(d.candidates);
        setRepetitions(d.repetitions || 1);
        setTokens(d.max_output_tokens || 2048);
    } api<{
        items: Candidate[];
        mode: string;
    }>("/labs/candidates").then(data => { setOptions(data.items); setMode(data.mode); if (!d?.candidates)
        setConfigs([{ capability_id: data.items[0]?.id || "", instructions: "" }, { capability_id: data.items[1]?.id || "", instructions: "" }]); }).catch(e => setError(message(e))); }, []);
    function update(index: number, patch: Partial<Config>) { setConfigs(current => current.map((c, i) => i === index ? { ...c, ...patch } : c)); }
    async function submit(e: FormEvent) { e.preventDefault(); if (pending.current)
        return; pending.current = true; setBusy(true); setError(""); const body = { goal, candidates: configs, repetitions, max_output_tokens: tokens }; save("mohalla-labs-draft", body); try {
        const result = await api<Comparison>("/labs", { method: "POST", body: JSON.stringify(body) });
        sessionStorage.removeItem("mohalla-labs-draft");
        location.assign(`/app/labs/${result.id}`);
    }
    catch (e) {
        setError(message(e) + " Check saved comparisons before starting again if the connection was interrupted.");
    }
    finally {
        pending.current = false;
        setBusy(false);
    } }
    return <><Heading eyebrow="NEW COMPARISON" title="Same task. Different approaches." description="Choose the variables, review the calls, then let Labs do the work."/><form className="ws-stack" onSubmit={submit}><fieldset disabled={busy} className="ws-card"><legend>1 · Task</legend><label htmlFor="labs-goal">What should every configuration work on?</label><textarea id="labs-goal" required maxLength={20000} rows={5} value={goal} onChange={e => setGoal(e.target.value)} placeholder="Enter a text task you have permission to use."/></fieldset><fieldset disabled={busy} className="ws-card"><legend>2 · Candidates</legend><p className="ws-help">Choose 2–3 configurations. Different instructions can be compared on the same model.</p>{configs.map((c, i) => <div className="ws-candidate" key={i}><label htmlFor={`candidate-${i}`}>Candidate {String.fromCharCode(65 + i)}</label><select id={`candidate-${i}`} required value={c.capability_id} onChange={e => update(i, { capability_id: e.target.value })}><option value="">Select a capability</option>{options.map(o => <option key={o.id} value={o.id}>{o.name} · {o.provider} · {o.model}</option>)}</select><label htmlFor={`instructions-${i}`}>Additional instructions (optional)</label><textarea id={`instructions-${i}`} rows={2} maxLength={4000} value={c.instructions} onChange={e => update(i, { instructions: e.target.value })}/><details><summary>Effective user prompt</summary><pre className="ws-output">{goal}{c.instructions ? `\n\nAdditional instructions:\n${c.instructions}` : ""}</pre><p className="ws-help">OpenAI-compatible calls additionally use the Mohalla system instruction and temperature 0.3. Anthropic uses default sampling.</p></details>{configs.length > 2 && <button className="text-button" type="button" onClick={() => setConfigs(configs.filter((_, index) => index !== i))}>Remove candidate</button>}</div>)}{configs.length < 3 && <button type="button" className="secondary-button" onClick={() => setConfigs([...configs, { capability_id: options[0]?.id || "", instructions: "" }])}>Add candidate</button>}<details className="ws-details"><summary>Execution limits</summary><label htmlFor="repetitions">Repetitions per candidate</label><select id="repetitions" value={repetitions} onChange={e => setRepetitions(Number(e.target.value))}>{[1, 2, 3].map(n => <option key={n}>{n}</option>)}</select><label htmlFor="token-limit">Maximum output tokens per call</label><input id="token-limit" type="number" min={1} max={4096} required value={tokens} onChange={e => setTokens(Number(e.target.value))}/></details></fieldset><section className="ws-card"><span className="eyebrow">3 · REVIEW</span><h2>{configs.length * repetitions} planned calls</h2><p>{configs.length} candidates × {repetitions} repetition{repetitions > 1 ? "s" : ""} · sequential execution</p><p>{tokens.toLocaleString()} output tokens per call · up to 60 seconds per call · 10-minute comparison deadline from submission</p><p className="ws-help">{mode === "mock" ? "Demo mode: no paid model calls. Results are simulated." : "Live mode: these calls may incur provider costs. Token limits are not an invoice guarantee."} You can leave the page after starting; a worker executes saved comparisons.</p><Notice error={error}/><div className="ws-actions"><button className="button" disabled={busy || !goal.trim() || configs.some(c => !c.capability_id)}>{busy ? "Saving comparison…" : "Start comparison"}</button><Link href="/app/labs" className="secondary-button">Saved comparisons</Link></div></section></form></>;
}
function Assessment({ experiment, execution, onSaved }: {
    experiment: string;
    execution: Execution;
    onSaved: () => void;
}) { const [rating, setRating] = useState("acceptable"); const [notes, setNotes] = useState(""); const [phrases, setPhrases] = useState(""); const [error, setError] = useState(""); const [busy, setBusy] = useState(false); async function submit(kind: string) { setBusy(true); setError(""); try {
    await api(`/labs/${experiment}/executions/${execution.id}/assessments`, { method: "POST", body: JSON.stringify({ kind, rating, notes, phrases: phrases.split("\n").filter(Boolean) }) });
    onSaved();
}
catch (e) {
    setError(message(e));
}
finally {
    setBusy(false);
} } return <details className="ws-details"><summary>Assess this output</summary><label htmlFor={`rating-${execution.id}`}>Your assessment</label><select id={`rating-${execution.id}`} value={rating} onChange={e => setRating(e.target.value)}><option value="acceptable">Acceptable</option><option value="needs_changes">Needs changes</option><option value="unusable">Unusable</option></select><label htmlFor={`notes-${execution.id}`}>Notes</label><textarea id={`notes-${execution.id}`} value={notes} maxLength={4000} onChange={e => setNotes(e.target.value)}/><button className="secondary-button" disabled={busy} onClick={() => submit("human")}>Save assessment</button><label htmlFor={`phrases-${execution.id}`}>Required phrases (one per line, case-sensitive)</label><textarea id={`phrases-${execution.id}`} value={phrases} onChange={e => setPhrases(e.target.value)}/><div className="ws-actions"><button className="secondary-button" disabled={busy || !phrases.trim()} onClick={() => submit("required_phrases")}>Check phrases</button><button className="secondary-button" disabled={busy} onClick={() => submit("valid_json")}>Check valid JSON</button></div><Notice error={error}/><p className="ws-help">These are personal assessments and limited property checks, not a correctness guarantee.</p></details>; }
export function ComparisonDetail({ id }: {
    id: string;
}) { const [data, setData] = useState<Comparison | null>(null); const [error, setError] = useState(""); const [tab, setTab] = useState(0); const [cancelling, setCancelling] = useState(false); async function load() { try {
    setData(await api<Comparison>(`/labs/${id}`));
    setError("");
}
catch (e) {
    setError(message(e));
} } useEffect(() => { void load(); }, [id]); const active = data?.status === "queued" || data?.status === "running"; useEffect(() => { if (!active)
    return; const timer = setInterval(load, 2500); return () => clearInterval(timer); }, [active, id]); if (!data)
    return <><Notice error={error}/><p role="status">{error ? "Comparison unavailable." : "Loading comparison…"}</p></>; const completed = data.executions.filter(e => !["pending", "dispatching"].includes(e.status)).length; return <><Heading eyebrow="EXPERIMENT LABS" title="A closer look at the results." description={data.goal}/><Notice error={error}/><div className="ws-card"><div className="ws-between"><Status value={data.status}/><span role="status">{completed} / {data.executions.length} calls finished</span></div><p>{data.status === "queued" ? "Waiting for the worker. You can leave and reopen this comparison." : active ? "Running sequentially. Saved results appear as each call finishes." : "Results are saved. Each output keeps its own execution and assessment record."}</p>{data.config.mode === "mock" && <p className="demo-notice">Demo comparison · simulated outputs, not measured model quality.</p>}<div className="ws-actions">{active && <button className="secondary-button" disabled={cancelling || data.cancel_requested} onClick={async () => { setCancelling(true); try {
    setData(await api<Comparison>(`/labs/${id}/cancel`, { method: "POST", body: "{}" }));
}
catch (e) {
    setError(message(e));
}
finally {
    setCancelling(false);
} }}>{data.cancel_requested ? "Stopping future calls…" : "Stop future calls"}</button>}<button className="secondary-button" onClick={() => { save("mohalla-labs-draft", { goal: data.goal, ...data.config }); location.assign("/app/labs/new"); }}>Duplicate comparison</button><a className="secondary-button" href={`/backend/v1/labs/${id}/export`}>Export JSON</a></div>{active && <p className="ws-help">Stopping prevents new dispatches. An active call may still finish and incur usage.</p>}</div><div className="ws-tabs" role="tablist" aria-label="Candidates">{data.config.candidates.map((_, i) => <button role="tab" id={`candidate-tab-${i}`} aria-controls={`candidate-panel-${i}`} aria-selected={tab === i} tabIndex={tab === i ? 0 : -1} onKeyDown={e => { if (["ArrowRight", "ArrowLeft"].includes(e.key)) {
    e.preventDefault();
    const next = (tab + (e.key === "ArrowRight" ? 1 : -1) + data.config.candidates.length) % data.config.candidates.length;
    setTab(next);
    document.getElementById(`candidate-tab-${next}`)?.focus();
} }} key={i} onClick={() => setTab(i)}>Candidate {String.fromCharCode(65 + i)}</button>)}</div><div className="ws-comparison-grid">{data.config.candidates.map((_, i) => <section id={`candidate-panel-${i}`} aria-labelledby={`candidate-tab-${i}`} className={`ws-comparison-column ${tab === i ? "is-selected" : ""}`} key={i}><h2>Candidate {String.fromCharCode(65 + i)}</h2>{data.executions.filter(e => e.configuration.candidate_index === i).map(e => <article className="ws-card" key={e.id}><span className="eyebrow">REPETITION {e.configuration.repetition}</span><h3>{e.configuration.capability.name}</h3><p className="ws-help">{e.configuration.capability.model_id}</p><Status value={e.status}/><Notice error={e.error || ""}/>{e.output ? <><pre className="ws-output">{e.output}</pre><Copy text={e.output}/></> : <p>{e.status === "pending" ? "Waiting for its turn." : e.status === "dispatching" ? "Provider call in progress…" : "No output was returned."}</p>}<details className="ws-details"><summary>Execution details</summary><Metadata execution={e}/><pre className="ws-output">{e.configuration.prompt}</pre></details>{e.status === "succeeded" && <Assessment experiment={id} execution={e} onSaved={load}/>}<div className="ws-assessments">{e.assessments.map(a => <div key={a.id}><strong>{a.kind.replaceAll("_", " ")} · {a.kind === "human" ? a.value.rating?.replaceAll("_", " ") : a.value.passed ? "Passed" : "Failed"}</strong><p>{a.value.notes}</p><small>{new Date(a.created_at).toLocaleString()} · {a.version}</small></div>)}</div></article>)}</section>)}</div></>; }
