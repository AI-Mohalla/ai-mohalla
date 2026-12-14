"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { FormEvent, useEffect, useRef, useState } from "react";

type Preference = "quality" | "speed" | "cost" | "balanced";

import { Icon, type IconName } from "./components/ui-icon";
import { AuthControls } from "./components/auth-controls";
import { FaqItem } from "./components/faq-item";
import { ThemePicker, type Theme } from "./components/theme-picker";
import { Badge, SelectionTile } from "./components/ui";

const brandPath = "/brand/ai-mohalla-43-option-05-logo-kit/svg/";
const docsUrl = (process.env.NEXT_PUBLIC_DOCS_URL || "http://localhost:4321").replace(/\/+$/, "");

const preferences: { id: Preference; label: string; icon: IconName; description: string }[] = [
  { id: "balanced", label: "Balanced", icon: "balanced", description: "Balance reasoning quality, response latency, and credit cost." },
  { id: "quality", label: "Quality", icon: "spark", description: "Prioritize the highest-capability model and multi-step depth." },
  { id: "speed", label: "Speed", icon: "speed", description: "Prioritize low-latency execution for rapid iteration." },
  { id: "cost", label: "Cost", icon: "cost", description: "Prioritize economical model routing to stretch credits." },
];

const examples: { icon: IconName; title: string; text: string; tag: string; description: string }[] = [
  {
    icon: "workflow",
    title: "Plan a complete product build.",
    text: "Research how to build a marriage portal and provide a complete technical implementation plan.",
    tag: "Multi-step",
    description: "Automatically decomposes complex goals into research, architecture, and technical synthesis steps.",
  },
  {
    icon: "spark",
    title: "Make difficult concepts click.",
    text: "Explain how AI orchestration works using an everyday analogy and concrete architecture trace.",
    tag: "Explain",
    description: "Routes conceptual questions to clear, articulate models with inspectable reasoning.",
  },
  {
    icon: "code",
    title: "Move your engineering forward.",
    text: "Implement a thread-safe token bucket rate limiter in Python with clear edge-case handling.",
    tag: "Code",
    description: "Selects code-specialized models cleanly without forcing manual switching.",
  },
];

const MODEL_ECOSYSTEM = [
  {
    id: "openai-gpt-4o",
    provider: "openai_compatible",
    title: "GPT-4o / GPT-4o Mini",
    subtitle: "OpenAI Compatible",
    desc: "Fast structured synthesis, coding assistance, and reliable JSON tool output.",
    badges: ["Balanced", "Low latency"],
  },
  {
    id: "anthropic-claude",
    provider: "anthropic",
    title: "Claude 3.5 Sonnet",
    subtitle: "Anthropic",
    desc: "Deep architectural design, nuanced technical writing, and careful code review.",
    badges: ["High quality", "200k context"],
  },
  {
    id: "gemini-flash",
    provider: "gemini",
    title: "Gemini 2.5 Flash",
    subtitle: "Google Gemini",
    desc: "Large-context analysis, rapid document synthesis, and economical multi-step passes.",
    badges: ["1M context", "High speed"],
  },
];

type PublicPlan = {
  id: string;
  name: string;
  description: string;
  monthly_credits: number;
  price_inr_paise: number;
  features: string[];
};

const FALLBACK_PLANS: PublicPlan[] = [
  {
    id: "free",
    name: "Free",
    description: "Starter access for automatic Chat orchestration and exploring workflows.",
    monthly_credits: 100,
    price_inr_paise: 0,
    features: ["100 monthly credits", "Chat Mode automatic routing", "Up to 10 workflow nodes"],
  },
  {
    id: "pro",
    name: "Pro",
    description: "Higher credit allowance, multi-agent pipelines, and extended history.",
    monthly_credits: 2500,
    price_inr_paise: 99900,
    features: ["2,500 monthly credits", "All Chat & Developer Mode models", "Higher concurrent executions"],
  },
  {
    id: "team",
    name: "Team",
    description: "High-capacity orchestration for engineering teams and complex workflows.",
    monthly_credits: 10000,
    price_inr_paise: 299900,
    features: ["10,000 monthly credits", "Highest concurrency & node limits", "Reusable custom workflow templates"],
  },
];

function formatPrice(paise: number) {
  if (paise <= 0) return "Free";
  return `₹${(paise / 100).toLocaleString("en-IN")}`;
}

function Logo() {
  return (
    <a className="brand" href="#top" aria-label="AI Mohalla home">
      <img className="logo-light" src={`${brandPath}lockup-horizontal-charcoal.svg`} width={164} height={57} alt="AI Mohalla" />
      <img className="logo-dark" src={`${brandPath}lockup-horizontal-white.svg`} width={164} height={57} alt="AI Mohalla" />
    </a>
  );
}

export default function HomePage() {
  const router = useRouter();
  const [goal, setGoal] = useState("");
  const [preference, setPreference] = useState<Preference>("balanced");
  const [theme, setTheme] = useState<Theme>("system");
  const [menuOpen, setMenuOpen] = useState(false);
  const [previewModel, setPreviewModel] = useState("anthropic-claude");
  const [plans, setPlans] = useState<PublicPlan[]>(FALLBACK_PLANS);
  const input = useRef<HTMLTextAreaElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    try {
      const draft = sessionStorage.getItem("mohalla-goal-draft");
      if (draft) {
        const saved = JSON.parse(draft);
        setGoal(saved.goal || "");
        if (["quality", "speed", "cost", "balanced"].includes(saved.preference)) {
          setPreference(saved.preference);
        }
      }
    } catch {}
    try {
      const saved = localStorage.getItem("mohalla-theme");
      if (saved === "light" || saved === "dark") setTheme(saved);
    } catch {}

    fetch("/backend/v1/plans", { cache: "no-store" })
      .then(async r => (r.ok ? ((await r.json()) as PublicPlan[]) : null))
      .then(data => {
        if (data && data.length > 0) setPlans(data);
      })
      .catch(() => {});
  }, []);

  function changeTheme(value: Theme) {
    setTheme(value);
    document.documentElement.dataset.theme = value;
    try {
      localStorage.setItem("mohalla-theme", value);
    } catch {}
  }

  function start(text?: string) {
    try {
      sessionStorage.setItem("mohalla-goal-draft", JSON.stringify({ goal: text ?? goal, preference }));
    } catch {}
    router.push("/app");
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    start(goal);
  }

  return (
    <div id="top" className="landing-root">
      <a className="skip-link" href="#workspace">Skip to workspace</a>

      <header
        className="site-header"
        onKeyDown={event => {
          if (event.key === "Escape" && menuOpen) {
            setMenuOpen(false);
            menuButton.current?.focus();
          }
        }}
      >
        <div className="navigation wrap">
          <Logo />
          <nav className={menuOpen ? "main-nav is-open" : "main-nav"} id="main-nav" aria-label="Main navigation">
            <Link href="/app" onClick={() => setMenuOpen(false)}>Chat Mode</Link>
            <Link href="/app/workflows" onClick={() => setMenuOpen(false)}>Developer Mode</Link>
            <a href="#models" onClick={() => setMenuOpen(false)}>Models</a>
            <a href="#pricing" onClick={() => setMenuOpen(false)}>Pricing</a>
            <a href={docsUrl} onClick={() => setMenuOpen(false)}>Docs <Icon name="arrow" /></a>
          </nav>
          <div className="nav-actions">
            <ThemePicker value={theme} onChange={changeTheme} />
            <AuthControls />
            <button
              ref={menuButton}
              className="menu-button"
              aria-expanded={menuOpen}
              aria-controls="main-nav"
              aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <Icon name={menuOpen ? "close" : "menu"} />
            </button>
          </div>
        </div>
      </header>

      <main>
        <section className="hero wrap" aria-labelledby="hero-title">
          <div className="hero-intro">
            <span className="eyebrow">
              <span className="status-dot" /> MULTI-MODEL AI ORCHESTRATION PLATFORM
            </span>
            <h1 id="hero-title">
              Describe the outcome.<br />
              <em>We orchestrate the models.</em>
            </h1>
            <p>
              Let AI Mohalla automatically classify your task and route across specialized models in Chat Mode, or design visual multi-agent pipelines in Developer Mode.
            </p>
            <div className="hero-cta-row">
              <Link className="button" href="/app">
                <Icon name="chat" />Open Chat Mode
              </Link>
              <Link className="secondary-button" href="/app/workflows">
                <Icon name="workflow" />Explore Developer Mode
              </Link>
            </div>
          </div>

          <div className="workspace" id="workspace" tabIndex={-1}>
            <form className="composer" onSubmit={onSubmit}>
              <div className="composer-heading">
                <label htmlFor="goal">What would you like to accomplish?</label>
                <span className="composer-mark"><Icon name="spark" /></span>
              </div>
              <textarea
                ref={input}
                id="goal"
                value={goal}
                onChange={event => setGoal(event.target.value)}
                placeholder="Describe a technical goal, architecture challenge, or research brief…"
                maxLength={20000}
                aria-describedby="goal-hint priority-description"
              />
              <div className="prompt-shortcuts" aria-label="Prompt starters">
                {examples.map(item => (
                  <button type="button" key={item.tag} onClick={() => start(item.text)}>
                    <Icon name={item.icon} />
                    {item.tag}: {item.title}
                  </button>
                ))}
              </div>
              <div className="composer-meta">
                <span id="goal-hint">AI Mohalla selects models, executes steps, and explains every routing choice.</span>
                <span className="tabular">{goal.length.toLocaleString()} / 20,000</span>
              </div>
              <div className="composer-controls">
                <fieldset>
                  <legend>Routing priority</legend>
                  <div className="preferences">
                    {preferences.map(item => (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={preference === item.id}
                        onClick={() => setPreference(item.id)}
                      >
                        <Icon name={item.icon} />
                        {item.label}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <button className="button" type="submit">
                  Launch in Chat Mode <Icon name="arrowRight" />
                </button>
              </div>
            </form>
            <p className="preference-hint" id="priority-description">
              {preferences.find(item => item.id === preference)?.description}
            </p>
          </div>

          <div className="hero-footnote">
            <span><Icon name="cpu" /> Automatic task classification</span>
            <span><Icon name="workflow" /> Visual multi-agent workflows</span>
            <span><Icon name="shield" /> Unified credit metering</span>
          </div>
        </section>

        <section className="landing-modes section wrap" aria-labelledby="modes-title">
          <div className="section-heading">
            <div>
              <span className="eyebrow">TWO WAYS TO ORCHESTRATE</span>
              <h2 id="modes-title">
                Effortless when you want.<br />
                <em>Explicit when you need it.</em>
              </h2>
            </div>
            <p>
              Start with natural language in Chat Mode, or switch into our visual graph builder whenever a task demands deterministic multi-agent collaboration.
            </p>
          </div>

          <div className="mode-showcase-grid">
            <article className="mode-card">
              <div className="ws-between">
                <Badge tone="brand">CHAT MODE</Badge>
                <Icon name="chat" />
              </div>
              <h3>Tell AI Mohalla what you want.</h3>
              <p>
                Describe an objective and pick your optimization target: Balanced, Quality, Speed, or Cost. Mohalla plans and executes behind the scenes.
              </p>
              <ul>
                <li>Classifies task domain and structural complexity automatically</li>
                <li>Decomposes complex asks into sequential specialized steps</li>
                <li>Automatic fallback with transparent model-selection traces</li>
              </ul>
              <div className="pipeline-strip">
                <span>Request</span>
                <span className="pipeline-arrow">→</span>
                <span>Plan</span>
                <span className="pipeline-arrow">→</span>
                <span>Route</span>
                <span className="pipeline-arrow">→</span>
                <span>Execute &amp; Trace</span>
              </div>
              <div>
                <Link className="secondary-button" href="/app">Try Chat Mode</Link>
              </div>
            </article>

            <article className="mode-card is-featured">
              <div className="ws-between">
                <Badge tone="brand">DEVELOPER MODE</Badge>
                <Icon name="workflow" />
              </div>
              <h3>Design how multiple AI agents collaborate.</h3>
              <p>
                An interactive visual workflow IDE where connected nodes exchange real data, iterate through reviewer loops, and stream live backend execution logs.
              </p>
              <ul>
                <li>Input, AI Agent, Conditional, Router, Human Approval &amp; Tool nodes</li>
                <li>Bounded feedback loops (e.g., Developer ↔ Reviewer revisions)</li>
                <li>7 ready-to-import templates including the Marriage Portal pipeline</li>
              </ul>
              <div className="pipeline-strip">
                <span>Researcher</span>
                <span className="pipeline-arrow">→</span>
                <span>Architect</span>
                <span className="pipeline-arrow">→</span>
                <span>Developer</span>
                <span className="pipeline-arrow">↺</span>
                <span>Reviewer</span>
              </div>
              <div>
                <Link className="button small" href="/app/templates">Browse 7 Templates</Link>
              </div>
            </article>
          </div>
        </section>

        <section className="ecosystem-section section" id="models" aria-labelledby="models-title">
          <div className="wrap">
            <div className="section-heading">
              <div>
                <span className="eyebrow">UNIFIED MODEL REGISTRY</span>
                <h2 id="models-title">
                  One platform across<br />
                  <em>specialized capabilities.</em>
                </h2>
              </div>
              <p>
                Access OpenAI, Anthropic, and Google Gemini capabilities under one account and unified credit ledger—selectable via clean model cards inside workflows and labs.
              </p>
            </div>

            <div className="ui-tile-grid cols-3" role="group" aria-label="Interactive model showcase">
              {MODEL_ECOSYSTEM.map(m => (
                <SelectionTile
                  key={m.id}
                  selected={previewModel === m.id}
                  onSelect={() => setPreviewModel(m.id)}
                  provider={m.provider}
                  title={m.title}
                  subtitle={m.subtitle}
                  description={m.desc}
                  badges={m.badges}
                />
              ))}
            </div>
          </div>
        </section>

        <section className="examples section wrap" id="examples" aria-labelledby="examples-title">
          <div className="section-heading">
            <div>
              <span className="eyebrow">STARTING POINTS</span>
              <h2 id="examples-title">
                One clear prompt.<br />
                <em>Inspectable execution.</em>
              </h2>
            </div>
            <p>Pick a real scenario below to load it directly into Chat Mode and inspect how Mohalla routes it.</p>
          </div>
          <div className="example-grid">
            {examples.map(item => (
              <button className="example-card" key={item.tag} onClick={() => start(item.text)}>
                <span className="example-top">
                  <Icon name={item.icon} className="example-icon" />
                  <span className="tag">{item.tag}</span>
                </span>
                <strong>{item.title}</strong>
                <span className="example-description">{item.description}</span>
                <span className="example-bottom">
                  Run this prompt <Icon name="arrowRight" />
                </span>
              </button>
            ))}
          </div>
        </section>

        <section className="how-section section wrap" id="how-it-works" aria-labelledby="how-title">
          <div className="how-intro">
            <span className="eyebrow">THOUGHTFUL ORCHESTRATION</span>
            <h2 id="how-title">
              Less tool-switching.<br />
              <em>More moving forward.</em>
            </h2>
            <p>
              From task understanding to credit accounting, every step is transparent, auditable, and isolated to your account.
            </p>
            <div className="neighborhood" aria-hidden="true">
              <div className="little-house"><Icon name="spark" /></div>
              <div className="little-house"><Icon name="text" /></div>
              <div className="little-house"><Icon name="workflow" /></div>
              <div className="little-house"><Icon name="code" /></div>
            </div>
            <span className="illustration-caption">Multiple models. One cohesive platform.</span>
          </div>
          <div className="steps">
            {[
              {
                title: "1. Understand & classify.",
                text: "Weighted signals evaluate domain, structural complexity, and required capabilities before committing credits.",
              },
              {
                title: "2. Route or compose.",
                text: "Chat Mode scores models by your Quality, Speed, Cost, or Balanced preference. Developer Mode lets you wire agents visually.",
              },
              {
                title: "3. Inspect everything.",
                text: "Revisit Chat traces, node inputs/outputs, conditional loops, token counts, and credit transactions anytime in History.",
              },
            ].map((item, i) => (
              <div className="step" key={item.title}>
                <span className="step-number">0{i + 1}</span>
                <div>
                  <h3>{item.title}</h3>
                  <p>{item.text}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="section wrap" id="pricing" aria-labelledby="pricing-title" style={{ borderTop: "1px solid var(--line)" }}>
          <div className="section-heading">
            <div>
              <span className="eyebrow">SUBSCRIPTIONS &amp; CREDITS</span>
              <h2 id="pricing-title">
                Predictable credits.<br />
                <em>Unified across every model.</em>
              </h2>
            </div>
            <p>Start free with monthly starter credits, upgrade as workflows grow, or add top-up credit packs whenever needed.</p>
          </div>
          <div className="billing-plans-grid">
            {plans.map(plan => (
              <article className={`ws-card billing-plan-card ${plan.id === "pro" ? "is-current" : ""}`} key={plan.id}>
                <div className="ws-between">
                  <h3>{plan.name}</h3>
                  {plan.id === "pro" && <Badge tone="brand">Popular</Badge>}
                </div>
                <p className="billing-plan-credits">
                  {formatPrice(plan.price_inr_paise)}{" "}
                  {plan.price_inr_paise > 0 && <span className="ws-help">/ month</span>}
                </p>
                <p className="ws-help">{plan.monthly_credits.toLocaleString()} monthly credits · {plan.description}</p>
                <ul className="billing-features">
                  {plan.features.map(f => <li key={f}>{f}</li>)}
                </ul>
                <div className="ws-actions">
                  <Link className={plan.id === "pro" ? "button small" : "secondary-button"} href="/signup">
                    Get started with {plan.name}
                  </Link>
                </div>
              </article>
            ))}
          </div>
        </section>

        <section className="developer section wrap" aria-labelledby="developer-title">
          <div>
            <span className="eyebrow">FOR DEVELOPERS</span>
            <h2 id="developer-title">
              Visual pipelines.<br />
              <em>Direct API access.</em>
            </h2>
            <p>
              Execute workflows visually or submit structured requests to our REST API with owner-scoped traces and predictable usage metering.
            </p>
            <a className="button small" href={`${docsUrl}/developers/quickstart/`}>
              Explore API Docs <Icon name="arrow" />
            </a>
            <span className="developer-note">Supports local mock/sandbox mode and live provider keys.</span>
          </div>
          <div className="code-panel">
            <div className="code-heading">
              <span><i /><i /><i /></span>
              <span>POST /v1/chat/sessions/&#123;id&#125;/messages</span>
              <span>JSON</span>
            </div>
            <pre>
              <code>
                <span className="code-muted">{"// Automatic task planning + routing"}</span>
                {'\n{\n  '}
                <span className="code-key">{'"content"'}</span>{': '}
                <span className="code-value">{'"Design a scalable checkout pipeline"'}</span>
                {',\n  '}
                <span className="code-key">{'"preference"'}</span>{': '}
                <span className="code-value">{'"balanced"'}</span>
                {'\n}'}
              </code>
            </pre>
            <div className="code-footer">
              <span className="status-dot" /> Returns final synthesis, model routing rationale &amp; step trace.
            </div>
          </div>
        </section>

        <section className="faq section wrap" aria-labelledby="faq-title">
          <div>
            <span className="eyebrow">QUESTIONS</span>
            <h2 id="faq-title">Clear answers.</h2>
            <p>Explore architecture and runtime guides in the <a href={docsUrl}>documentation</a>.</p>
          </div>
          <div className="faq-list">
            {[
              {
                question: "Do I have to manually pick a model in Chat Mode?",
                answer: "No. Chat Mode classifies your request, estimates complexity, chooses appropriate models per step, and exposes the routing rationale afterward.",
              },
              {
                question: "What can I build in Developer Mode?",
                answer: "You can connect Input, AI Agent, Conditional, Router, Human Approval, Tool, Utility, and Output nodes on an interactive canvas with bounded feedback loops and live SSE execution inspection.",
              },
              {
                question: "How are credits billed across Chat Mode and Workflows?",
                answer: "Both modes share a centralized reservation and settlement ledger. Credits are estimated upfront, settled based on actual execution usage, and unused holds or eligible failures are released.",
              },
              {
                question: "How do mock/sandbox vs. live modes work?",
                answer: "By default in development, PROVIDER_MODE=mock and PAYMENT_MODE=sandbox let you test multi-step orchestration, workflows, and Razorpay checkout flows safely without external credentials. Live mode validates real API keys explicitly.",
              },
            ].map(item => (
              <FaqItem key={item.question} question={item.question} answer={item.answer} />
            ))}
          </div>
        </section>

        <section className="closing wrap">
          <Icon name="flower" className="closing-symbol" />
          <div>
            <h2>Bring your AI capabilities under one roof.</h2>
            <p>Start in Chat Mode for instant answers or build custom multi-agent workflows in minutes.</p>
          </div>
          <button className="button" onClick={() => start()}>
            Open Workspace <Icon name="arrowRight" />
          </button>
        </section>
      </main>

      <footer className="footer wrap">
        <div className="footer-top">
          <div>
            <Logo />
            <p>Adaptive multi-model AI orchestration.</p>
          </div>
          <nav aria-label="Footer navigation">
            <Link href="/app">Chat Mode</Link>
            <Link href="/app/workflows">Developer Mode</Link>
            <Link href="/app/templates">Templates</Link>
            <Link href="/app/billing">Billing</Link>
            <a href={docsUrl}>Docs <Icon name="arrow" /></a>
          </nav>
        </div>
        <div className="footer-bottom">
          <span>© {new Date().getFullYear()} AI Mohalla</span>
          <span>Chat Mode · Developer Mode · Unified Credits</span>
          <a href="#top">Back to top <Icon name="up" /></a>
        </div>
      </footer>
    </div>
  );
}
