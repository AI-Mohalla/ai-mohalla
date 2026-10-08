"use client";

import { FormEvent, useState } from "react";

type Preference = "quality" | "speed" | "cost" | "balanced";

type Trace = {
  capability_id: string;
  capability_name: string;
  selection_reason: string;
  provider_key: string;
  latency_ms: number;
  cost_tier: number;
  fallback_used: boolean;
};

type RunResponse = {
  run_id: string;
  status: string;
  output: string;
  error: string | null;
  trace: Trace | null;
};

const PREFERENCES: { id: Preference; label: string }[] = [
  { id: "balanced", label: "Balanced" },
  { id: "quality", label: "Quality" },
  { id: "speed", label: "Speed" },
  { id: "cost", label: "Cost" },
];

export default function HomePage() {
  const [goal, setGoal] = useState("");
  const [preference, setPreference] = useState<Preference>("balanced");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<RunResponse | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const response = await fetch("/backend/v1/runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ goal, preference }),
      });
      if (!response.ok) {
        throw new Error(`API returned ${response.status}. Is the API running on port 8000?`);
      }
      const data = (await response.json()) as RunResponse;
      setResult(data);
      if (data.status === "failed") {
        setError(data.error || "The run failed.");
      }
    } catch (err) {
      setResult(null);
      setError(err instanceof Error ? err.message : "Request failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main>
      <header>
        <h1>AI Mohalla</h1>
        <p>Tell Mohalla what you want to accomplish. It selects a capability for you.</p>
      </header>

      <form onSubmit={onSubmit}>
        <label htmlFor="goal">Goal</label>
        <textarea
          id="goal"
          value={goal}
          onChange={(event) => setGoal(event.target.value)}
          placeholder="Explain this idea, summarize a document, draft a plan…"
          required
        />

        <div className="prefs" role="group" aria-label="Preference">
          {PREFERENCES.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-pressed={preference === item.id}
              onClick={() => setPreference(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>

        <button className="submit" type="submit" disabled={loading || !goal.trim()}>
          {loading ? "Working…" : "Ask Mohalla"}
        </button>
      </form>

      {error ? <p className="error">{error}</p> : null}

      {result?.output ? (
        <section className="result">
          <h2>Outcome</h2>
          <pre>{result.output}</pre>
        </section>
      ) : null}

      {result?.trace ? (
        <section className="trace">
          <h2>What ran</h2>
          <dl>
            <dt>Capability</dt>
            <dd>{result.trace.capability_name}</dd>
            <dt>Why</dt>
            <dd>{result.trace.selection_reason}</dd>
            <dt>Latency</dt>
            <dd>{result.trace.latency_ms} ms</dd>
            <dt>Cost tier</dt>
            <dd>{result.trace.cost_tier} / 3</dd>
            <dt>Provider</dt>
            <dd>{result.trace.provider_key}</dd>
          </dl>
        </section>
      ) : null}
    </main>
  );
}
