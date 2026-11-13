"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

type Preference = "quality" | "speed" | "cost" | "balanced";
import { Icon, type IconName } from "./components/ui-icon";
import { AuthControls } from "./components/auth-controls";
import { FaqItem } from "./components/faq-item";
import { ThemePicker, type Theme } from "./components/theme-picker";
type Trace = { capability_name: string; selection_reason: string; provider_key: string; latency_ms: number; cost_tier: number; fallback_used: boolean };
type RunResponse = { run_id: string; status: string; output: string; error: string | null; trace: Trace | null };
const brandPath = "/brand/ai-mohalla-43-option-05-logo-kit/svg/";
const docsUrl = (process.env.NEXT_PUBLIC_DOCS_URL || "http://localhost:4321").replace(/\/+$/, "");
const preferences: { id: Preference; label: string; icon: IconName; description: string }[] = [
  { id: "balanced", label: "Balanced", icon: "balanced", description: "A balance of quality, speed, and relative cost." },
  { id: "quality", label: "Quality", icon: "spark", description: "Prioritize a more capable answer for a demanding task." },
  { id: "speed", label: "Speed", icon: "speed", description: "Prioritize a quick response to keep things moving." },
  { id: "cost", label: "Cost", icon: "cost", description: "Prioritize a lower relative cost. This is not a price quote." },
];
const examples: { icon: IconName; title: string; text: string; tag: string; color: string; description: string }[] = [
  { icon: "spark", title: "Make a complex idea click.", text: "Explain how AI orchestration works using a simple, everyday analogy.", tag: "Explain", color: "sage", description: "A fresh perspective on something you want to understand." },
  { icon: "text", title: "Get to the important bits.", text: "Summarize the following text into three key takeaways:\n\n", tag: "Summarize", color: "peach", description: "Turn a wall of text into a clear, useful starting point." },
  { icon: "code", title: "Move your code forward.", text: "Write a Python function that removes duplicates from a list while preserving its order. Explain how it works.", tag: "Code", color: "lavender", description: "Work through a problem, one understandable step at a time." },
];
function Logo() {
  return <a className="brand" href="#top" aria-label="AI Mohalla home"><img className="logo-light" src={`${brandPath}lockup-horizontal-charcoal.svg`} width={180} height={63} alt="AI Mohalla" /><img className="logo-dark" src={`${brandPath}lockup-horizontal-white.svg`} width={180} height={63} alt="AI Mohalla" /></a>;
}
function Arrow() { return <Icon name="arrow" />; }
export default function HomePage() {
  const [goal, setGoal] = useState("");
  const [preference, setPreference] = useState<Preference>("balanced");
  const [theme, setTheme] = useState<Theme>("system");
  const [menuOpen, setMenuOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RunResponse | null>(null);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const answer = useRef<HTMLElement>(null);
  const submitting = useRef(false);
  useEffect(() => {
    try {
      const draft = sessionStorage.getItem("mohalla-goal-draft");
      if (draft) { const saved = JSON.parse(draft); setGoal(saved.goal || ""); if (["quality", "speed", "cost", "balanced"].includes(saved.preference)) setPreference(saved.preference); sessionStorage.removeItem("mohalla-goal-draft"); }
    } catch {}
    try { const saved = localStorage.getItem("mohalla-theme"); if (saved === "light" || saved === "dark") setTheme(saved); } catch {}
    if (!("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) { entry.target.classList.add("revealed"); observer.unobserve(entry.target); }
    }), { threshold: 0.08 });
    document.querySelectorAll("[data-reveal]").forEach(element => { element.classList.add("reveal-ready"); observer.observe(element); });
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    if (result) answer.current?.scrollIntoView({ behavior: "auto", block: "nearest" });
  }, [result]);
  function changeTheme(value: Theme) {
    setTheme(value);
    document.documentElement.dataset.theme = value;
    try { localStorage.setItem("mohalla-theme", value); } catch {}
  }
  function start(text?: string) {
    if (loading) return;
    if (text !== undefined) setGoal(text);
    setMenuOpen(false);
    input.current?.focus({ preventScroll: true });
    input.current?.scrollIntoView({ behavior: "auto", block: "center" });
  }
  function newGoal() { setGoal(""); setResult(null); setError(null); setCopied(false); setCopyError(false); start(""); }
  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (submitting.current || !goal.trim()) return;
    submitting.current = true;
    setLoading(true); setError(null); setResult(null); setCopied(false); setCopyError(false);
    try {
      const response = await fetch("/backend/v1/runs", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ goal: goal.trim(), preference }) });
      if (response.status === 401) {
        try { sessionStorage.setItem("mohalla-goal-draft", JSON.stringify({ goal, preference })); } catch {}
        window.location.assign("/login");
        return;
      }
      if (!response.ok) throw new Error(response.status === 422 ? "Please check your goal and try again. Goals can be up to 20,000 characters." : response.status >= 500 ? "Mohalla is unavailable right now. Please try again in a moment." : `Your request couldn’t be completed (${response.status}). Please try again.`);
      const data = await response.json() as RunResponse;
      setResult(data);
      if (data.status === "failed") setError(data.error || "This run couldn’t be completed. Your goal is still here; you can try again.");
    } catch (err) {
      setError(err instanceof TypeError ? "We couldn’t reach Mohalla. Check your connection and try again." : err instanceof Error ? err.message : "Something went wrong. Please try again.");
    } finally { setLoading(false); submitting.current = false; }
  }
  async function copyOutput() {
    try { await navigator.clipboard.writeText(result?.output || ""); setCopied(true); setCopyError(false); }
    catch { setCopyError(true); }
  }
  return <div id="top">
    <a className="skip-link" href="#workspace">Skip to workspace</a>
    <header className="site-header" onKeyDown={event => { if (event.key === "Escape" && menuOpen) { setMenuOpen(false); menuButton.current?.focus(); } }}>
      <div className="navigation wrap"><Logo />
        <nav className={menuOpen ? "main-nav is-open" : "main-nav"} id="main-nav" aria-label="Main navigation">
          <a href="#how-it-works" onClick={() => setMenuOpen(false)}>How it works</a><a href="#examples" onClick={() => setMenuOpen(false)}>Examples</a><a href={docsUrl}>Docs <Arrow /></a>
        </nav>
        <div className="nav-actions"><ThemePicker value={theme} onChange={changeTheme} /><AuthControls /><button ref={menuButton} className="menu-button" aria-expanded={menuOpen} aria-controls="main-nav" aria-label={menuOpen ? "Close navigation" : "Open navigation"} onClick={() => setMenuOpen(!menuOpen)}><Icon name={menuOpen ? "close" : "menu"} /></button></div>
      </div>
    </header>
    <main>
      <section className="hero wrap" aria-labelledby="hero-title">
        <div className="hero-intro"><span className="eyebrow"><span className="status-dot" /> A LITTLE LESS COMPLEXITY. A LOT MORE POSSIBILITY.</span><h1 id="hero-title">Your goal.<br /><em>The right AI.</em></h1><p>From a tricky question to your next breakthrough.<br className="desktop-break" /> Tell us what you need. We’ll find the AI to help.</p></div>
        <div className="workspace" id="workspace" tabIndex={-1}>
          <form className="composer" onSubmit={onSubmit} aria-busy={loading}>
            <div className="composer-heading"><label htmlFor="goal">What would you like to accomplish?</label><span className="composer-mark"><Icon name="spark" /></span></div>
            <textarea ref={input} id="goal" value={goal} onChange={event => setGoal(event.target.value)} placeholder="Describe your goal. Add any context or format you have in mind…" required maxLength={20000} disabled={loading} aria-describedby="goal-hint priority-description" />
            <div className="prompt-shortcuts" aria-label="Prompt starters">{examples.map(item => <button type="button" key={item.tag} disabled={loading} onClick={() => start(item.text)}><Icon name={item.icon} />{item.tag === "Explain" ? "Explain a concept" : item.tag === "Summarize" ? "Summarize text" : "Help with code"}</button>)}</div>
            <div className="composer-meta"><span id="goal-hint">A little context makes a better starting point.</span><span>{goal.length.toLocaleString()} / 20,000</span></div>
            <div className="composer-controls"><fieldset disabled={loading}><legend>What matters most?</legend><div className="preferences">{preferences.map(item => <button key={item.id} type="button" aria-pressed={preference === item.id} onClick={() => setPreference(item.id)}><Icon name={item.icon} />{item.label}</button>)}</div></fieldset><button className="button submit" type="submit" disabled={loading || !goal.trim()}>{loading ? "Working on it…" : "Ask Mohalla"}{loading ? <span className="spinner" aria-hidden="true" /> : <Arrow />}</button></div>
          </form>
          <p className="preference-hint" id="priority-description">{preferences.find(item => item.id === preference)?.description}</p>
          <div className="run-status" role="status">{loading && <p><span className="spinner" aria-hidden="true" /> Mohalla is working on your goal. Your answer will appear here.</p>}</div>
          {error && <div className="error" role="alert"><strong>We couldn’t complete this goal.</strong><p>{error}</p><button className="text-button" onClick={() => start()}>Return to your goal <Arrow /></button></div>}
          {result && <section ref={answer} className="answer" aria-label="Your result"><div className="answer-heading"><span className="eyebrow">{result.status === "failed" ? "RUN DETAILS" : "YOUR ANSWER"}</span><div className="answer-actions">{result.output && <button className="secondary-button" onClick={copyOutput}><Icon name={copied ? "check" : "copy"} />{copied ? "Copied" : "Copy answer"}</button>}<button className="text-button" onClick={newGoal}>New goal <Icon name="plus" /></button></div></div><p className="sr-only" role="status">{result.status === "failed" ? "Run failed." : "Your answer is ready."}</p>{result.trace?.provider_key === "mock" && <p className="demo-notice">Demo response · This run used the mock adapter, not a live model.</p>}{result.output && <pre className="answer-content">{result.output}</pre>}<div role="status">{copied && <span className="copy-feedback">Answer copied to clipboard.</span>}{copyError && <p className="copy-feedback">Copy is unavailable. Select the answer text and copy it directly.</p>}</div>{result.trace && <details className="trace" open={result.status === "failed"}><summary>Behind the answer <span>{result.trace.capability_name} · {result.trace.latency_ms.toLocaleString()} ms</span></summary><p>{result.trace.selection_reason}</p><dl><div><dt>Capability</dt><dd>{result.trace.capability_name}</dd></div><div><dt>Provider</dt><dd>{result.trace.provider_key}</dd></div><div><dt>Relative cost tier</dt><dd>{result.trace.cost_tier} / 3 · not a bill</dd></div><div><dt>Fallback used</dt><dd>{result.trace.fallback_used ? "Yes" : "No"}</dd></div></dl></details>}</section>}
        </div>
        <div className="hero-footnote"><span>No model picking.</span><span>Your priorities, upfront.</span><span>A look behind every answer.</span></div>
      </section>
      <section className="examples section wrap" id="examples" aria-labelledby="examples-title" data-reveal><div className="section-heading"><div><span className="eyebrow">A PLACE TO BEGIN</span><h2 id="examples-title">One small prompt.<br className="mobile-break" /> A new possibility.</h2></div><p>Try a starting point.<br />Then take it in your own direction.</p></div><div className="example-grid">{examples.map(item => <button className={`example-card ${item.color}`} key={item.tag} disabled={loading} onClick={() => start(item.text)}><span className="example-top"><Icon name={item.icon} className="example-icon" /><span className="tag">{item.tag}</span></span><strong>{item.title}</strong><span className="example-description">{item.description}</span><span className="example-bottom">Try this prompt <Arrow /></span></button>)}</div></section>
      <section className="how-section section wrap" id="how-it-works" aria-labelledby="how-title" data-reveal><div className="how-intro"><span className="eyebrow">THOUGHTFUL BY DESIGN</span><h2 id="how-title">Less figuring out.<br /><em>More moving forward.</em></h2><p>A simple path from “what if” to a useful answer. You set the direction. Mohalla handles the selection.</p><div className="neighborhood" aria-hidden="true"><div className="little-house sage"><Icon name="spark" /></div><div className="little-house peach"><Icon name="text" /></div><div className="little-house olive"><Icon name="flower" /></div><div className="little-house lavender"><Icon name="code" /></div></div><span className="illustration-caption">Different strengths. One neighborhood.</span></div><div className="steps">{[{ title: "Start with what you need.", text: "An idea to understand, text to simplify, a coding problem to solve. Describe the outcome in your own words." }, { title: "Choose what matters.", text: "Quality, speed, cost—or a balance of all three. Mohalla uses your priority to select a suitable capability." }, { title: "Get an answer. See the why.", text: "Read your result, copy what’s useful, and explore what ran, why it was chosen, and how long execution took." }].map((item, i) => <div className="step" key={item.title}><span className="step-number">0{i + 1}</span><div><h3>{item.title}</h3><p>{item.text}</p></div></div>)}</div></section>
      <section className="benefits section" aria-labelledby="benefits-title"><div className="wrap" data-reveal><span className="eyebrow">BUILT AROUND YOU</span><h2 id="benefits-title">The goal stays yours.<br />The complexity gets smaller.</h2><div className="benefit-grid">{[{ icon: "arrow", title: "Outcomes come first.", text: "Ask for the thing you need. You don’t have to compare a catalog of models before you begin." }, { icon: "balanced", title: "Your priorities count.", text: "Change the balance for each goal. A quick explanation and a demanding coding task may call for different priorities." }, { icon: "cost", title: "Clarity behind the result.", text: "See the selected capability, selection reason, execution time, and relative cost tier in your run details." }].map(item => <article key={item.title}><span className="benefit-icon"><Icon name={item.icon as IconName} /></span><h3>{item.title}</h3><p>{item.text}</p></article>)}</div></div></section>
      <section className="developer section wrap" aria-labelledby="developer-title" data-reveal><div><span className="eyebrow">FOR THE BUILDERS</span><h2 id="developer-title">Same idea.<br /><em>Your application.</em></h2><p>Send a goal and a preference through one API. Get a result with an explanatory trace, ready to use in your own interface.</p><a className="button" href={`${docsUrl}/developers/quickstart/`}>Explore the API <Arrow /></a><span className="developer-note">Local development available today.</span></div><div className="code-panel"><div className="code-heading"><span><i /><i /><i /></span><span>POST /v1/runs</span><span>JSON</span></div><pre><code><span className="code-muted">{"// Start with the outcome"}</span>{'\n{\n  '}<span className="code-key">{"\"goal\""}</span>{': '}<span className="code-value">{"\"Explain AI orchestration simply\""}</span>{',\n  '}<span className="code-key">{"\"preference\""}</span>{': '}<span className="code-value">{"\"balanced\""}</span>{'\n}'}</code></pre><div className="code-footer"><span className="status-dot" /> One request. A result and its reasoning.</div></div></section>
      <section className="faq section wrap" aria-labelledby="faq-title" data-reveal><div><span className="eyebrow">A LITTLE MORE CLARITY</span><h2 id="faq-title">Good questions.</h2><p>More to explore in the <a href={docsUrl}>documentation <Arrow /></a></p></div><div className="faq-list">{[{ question: "Do I need to choose an AI model?", answer: "No. Describe your goal and choose a priority. Mohalla selects a capability in the backend based on task compatibility and configured quality, speed, and cost tiers." }, { question: "What can I use Mohalla for today?", answer: "You can submit text goals such as explanations, summaries, and coding questions. Each run uses one capability. Create an account or sign in to submit a goal. Agents, tools, multi-step workflows, and a run history interface are future work." }, { question: "Are responses live or a demo?", answer: "That depends on the server configuration. Demo runs use a mock adapter and are clearly labeled above the answer. Live mode requires a configured provider; it does not silently substitute demo output." }, { question: "Does the cost preference show what I’ll pay?", answer: "No. Cost is a relative catalog tier used for selection, not a measured charge or billing estimate. Quality and speed tiers are configured metadata, not performance guarantees." }].map(item => <FaqItem key={item.question} question={item.question} answer={item.answer} />)}</div></section>
      <section className="closing wrap" data-reveal><Icon name="flower" className="closing-symbol" /><div><h2>Make room for your next idea.</h2><p>A whole mohalla of possibility starts with a goal.</p></div><button className="button" onClick={() => start()}>Start something <Arrow /></button></section>
    </main>
    <footer className="footer wrap"><div className="footer-top"><div><Logo /><p>A neighborhood of possibility.</p></div><nav aria-label="Footer navigation"><a href="#workspace">Workspace</a><a href="#how-it-works">How it works</a><a href={docsUrl}>Documentation <Arrow /></a></nav></div><div className="footer-bottom"><span>© {new Date().getFullYear()} AI Mohalla</span><span>Built around your goal.</span><a href="#top">Back to top <Icon name="up" /></a></div></footer>
  </div>;
}
