"use client";
import { FormEvent, useRef, useState } from "react";
type Preference = "quality" | "speed" | "cost" | "balanced";
type Trace = { capability_name: string; selection_reason: string; provider_key: string; latency_ms: number; cost_tier: number; fallback_used: boolean };
type RunResponse = { run_id: string; status: string; output: string; error: string | null; trace: Trace | null };
const preferences: { id: Preference; label: string; icon: string; description: string }[] = [
  { id: "balanced", label: "Balanced", icon: "◒", description: "A thoughtful balance of quality, speed, and cost." },
  { id: "quality", label: "Best quality", icon: "✧", description: "Prioritize a more capable answer for demanding tasks." },
  { id: "speed", label: "Fastest", icon: "ϟ", description: "Prioritize a quick response to keep things moving." },
  { id: "cost", label: "Lowest cost", icon: "◎", description: "Prioritize an economical capability for your goal." },
];
const examples = [
  { icon: "✎", title: "Make sense of an idea", text: "Explain how AI orchestration works using a simple, everyday analogy.", tag: "Understand", color: "peach" },
  { icon: "≋", title: "Find the important bits", text: "Summarize the following text into three key takeaways:\n\n", tag: "Summarize", color: "sage" },
  { icon: "⌘", title: "Build something useful", text: "Write a Python function that removes duplicates from a list while preserving its order. Explain how it works.", tag: "Create", color: "lavender" },
];
export default function HomePage() {
  const [goal, setGoal] = useState("");
  const [preference, setPreference] = useState<Preference>("balanced");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RunResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  function start(text?: string) {
    if (text !== undefined) setGoal(text);
    input.current?.focus();
    input.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }
  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (loading || !goal.trim()) return;
    setLoading(true); setError(null); setResult(null); setCopied(false);
    try {
      const response = await fetch("/backend/v1/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ goal: goal.trim(), preference }) });
      if (!response.ok) throw new Error(response.status === 422 ? "Please check your goal and try again. Goals can be up to 20,000 characters." : response.status >= 500 ? "Mohalla couldn’t connect right now. Please try again in a moment." : `Your request couldn’t be completed (${response.status}). Please try again.`);
      const data = (await response.json()) as RunResponse;
      setResult(data);
      if (data.status === "failed") setError(data.error || "This run couldn’t be completed. Please try again.");
    } catch (err) {
      setError(err instanceof TypeError ? "We couldn’t reach Mohalla. Check your connection and try again." : err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally { setLoading(false); }
  }
  async function copyOutput() {
    try { await navigator.clipboard.writeText(result?.output || ""); setCopied(true); }
    catch { setError("Copy isn’t available in this browser. Select and copy the answer directly."); }
  }
  return <div className="site-shell">
    <a className="skip-link" href="#workspace">Skip to workspace</a>
    <header className="navigation">
      <a className="brand" href="#" aria-label="AI Mohalla home"><img className="brand-logo" src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-charcoal.svg" alt="ai mohalla" width={200} height={70} /><span className="beta">BETA</span></a>
      <nav aria-label="Main navigation"><a href="#how-it-works">How it works</a><a href="#possibilities">Explore possibilities</a><a className="docs-link" href="/docs/">Docs</a></nav>
      <button className="pill dark nav-cta" onClick={() => start()}>Enter the mohalla <span className="arrow">↗</span></button>
    </header>
    <main>
      <section className="hero">
        <div className="eyebrow"><span className="status-dot" /> A LITTLE LESS COMPLEXITY. A LOT MORE POSSIBILITY.</div>
        <h1>Your ambition.<br /><em>A whole mohalla of AI.</em></h1>
        <p>One place to turn “what if” into what’s next.<br />Bring your goal. We’ll find the right AI for the job.</p>
        <a className="pill dark hero-cta" href="#workspace">Let’s make it happen <span className="arrow">↗</span></a>
        <div className="neighborhood" aria-hidden="true">
          <div className="house house-one"><span className="house-tag">THE BIG PICTURE</span><div className="orbit-art"><i /><i /><i /><b>✦</b></div><span className="house-name">A little clarity.<span>Understand & explain</span></span></div>
          <div className="house house-two"><span className="house-tag">LESS, BUT BETTER</span><div className="paper-art"><i /><i /><i /><b>≋</b></div><span className="house-name">Find the essence.<span>Summarize & simplify</span></span></div>
          <div className="house house-three"><span className="house-tag">HELLO, POSSIBILITY</span><div className="flower-art">✳</div><span className="house-name">Something new.<span>Write & create</span></span></div>
          <div className="house house-four"><span className="house-tag">IDEAS INTO ACTION</span><div className="code-art"><span>↗</span><b>{"{ }"}</b><small>make_it_happen()</small></div><span className="house-name">Build your next.<span>Code & problem-solve</span></span></div>
          <div className="house house-five"><span className="house-tag">YOUR OWN DIRECTION</span><div className="sun-art">✺</div><span className="house-name">Start anywhere.<span>Ask & explore</span></span></div>
        </div>
        <div className="hero-caption"><span>Different strengths. One thoughtful experience.</span><span className="caption-line" /><span>Built around your goal.</span></div>
      </section>
      <section id="workspace" className="workspace section-width">
        <div className="section-heading"><div><span className="eyebrow">YOUR NEXT GOOD IDEA STARTS HERE</span><h2>What’s on your mind?</h2></div><span className="workspace-note"><span className="little-star">✧</span> You bring the goal.<br />We bring the right capability.</span></div>
        <form className="composer" onSubmit={onSubmit} aria-busy={loading}>
          <label className="sr-only" htmlFor="goal">What would you like to accomplish?</label>
          <textarea ref={input} id="goal" value={goal} onChange={event => setGoal(event.target.value)} placeholder="Explain an idea, untangle a problem, create something new…" required maxLength={20000} disabled={loading} aria-describedby="goal-hint" />
          <div className="composer-bottom"><span id="goal-hint">A clear goal is a great beginning.</span><span>{goal.length.toLocaleString()} / 20,000</span></div>
          <div className="composer-controls"><fieldset disabled={loading}><legend>What matters most?</legend><div className="preferences">{preferences.map(item => <button key={item.id} type="button" aria-pressed={preference === item.id} onClick={() => setPreference(item.id)}><span aria-hidden="true">{item.icon}</span>{item.label}</button>)}</div></fieldset><button className="pill dark submit" type="submit" disabled={loading || !goal.trim()}>{loading ? "Finding your answer…" : "Ask Mohalla"}<span className={loading ? "spinner" : "arrow"} aria-hidden="true">{loading ? "" : "↗"}</span></button></div>
        </form>
        <p className="preference-hint">{preferences.find(item => item.id === preference)?.description} <span>No model picking needed.</span></p>
        <div aria-live="polite" aria-atomic="true">{loading && <div className="loading-state"><span className="spinner" /> Your goal is in good company. Mohalla is working on it.</div>}{error && <div className="error" role="alert"><strong>A little bump in the road.</strong><p>{error}</p><button type="button" onClick={() => start()}>Back to your goal ↗</button></div>}</div>
        {result && <section className="answer" aria-label="Your result" aria-live="polite"><div className="answer-heading"><span className="eyebrow">{result.status === "failed" ? "RUN DETAILS" : "A LITTLE CLOSER TO YOUR GOAL"}</span>{result.output && <button onClick={copyOutput} className="copy-button">{copied ? "Copied ✓" : "Copy answer ↗"}</button>}</div>{result.trace?.provider_key === "mock" && <p className="demo-notice">Demo response · A live model isn’t connected yet.</p>}{result.output && <pre>{result.output}</pre>}{result.trace && <details className="trace" open={result.status === "failed"}><summary>Behind the answer <span>{result.trace.capability_name} · {result.trace.latency_ms.toLocaleString()} ms</span></summary><p>{result.trace.selection_reason}</p><dl><div><dt>Capability</dt><dd>{result.trace.capability_name}</dd></div><div><dt>Provider</dt><dd>{result.trace.provider_key}</dd></div><div><dt>Cost tier</dt><dd>{result.trace.cost_tier} / 3 · relative estimate</dd></div><div><dt>Fallback used</dt><dd>{result.trace.fallback_used ? "Yes" : "No"}</dd></div></dl></details>}</section>}
        <div id="possibilities" className="examples-header"><span>NEED A SPARK? START WITH ONE OF THESE.</span><span>↓</span></div>
        <div className="example-grid">{examples.map(item => <button className={`example-card ${item.color}`} key={item.tag} disabled={loading} onClick={() => start(item.text)}><span className="example-top"><span className="example-icon">{item.icon}</span><span className="example-tag">{item.tag}</span></span><strong>{item.title}</strong><span className="example-bottom">Try a starting prompt <span>↗</span></span></button>)}</div>
      </section>
      <section id="how-it-works" className="how-section section-width"><div className="how-intro"><span className="eyebrow">THOUGHTFUL BY DESIGN</span><h2>A world of AI.<br /><em>One simple beginning.</em></h2><p>The best tool is the one you don’t have to spend all day looking for.</p><a href="#workspace">Find your starting point <span>↗</span></a></div><div className="steps">{[{ title: "Tell us where you want to go.", text: "An idea to understand, a first draft, a tricky bit of code. Start with the outcome you have in mind." }, { title: "Set your priorities.", text: "More depth? Less waiting? Lower cost? Choose what matters, and Mohalla selects a suitable capability." }, { title: "Get an answer. See the why.", text: "Your result comes with a look behind the scenes: what ran, why it was chosen, and how long it took." }].map((item, i) => <div className="step" key={item.title}><span>0{i + 1}</span><div><h3>{item.title}</h3><p>{item.text}</p></div></div>)}</div></section>
      <section className="closing section-width"><span className="closing-star" aria-hidden="true">✳</span><div><h2>Big ideas feel at home here.</h2><p>Less choosing models. More moving things forward.</p></div><button className="pill dark" onClick={() => start()}>Bring your next idea <span className="arrow">↗</span></button></section>
    </main>
    <footer className="section-width"><a className="brand" href="#" aria-label="AI Mohalla home"><img className="brand-logo" src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-charcoal.svg" alt="ai mohalla" width={180} height={63} /></a><span>A neighborhood of possibility.</span><span>Made for curious minds. © {new Date().getFullYear()}</span></footer>
  </div>;
}
