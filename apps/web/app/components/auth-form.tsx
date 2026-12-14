"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Icon } from "./ui-icon";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const signup = mode === "signup";
  function destination() {
    const next = new URLSearchParams(window.location.search).get("next") || "/app";
    return /^\/app(?:\/[^\\?#]*)?(?:\?[^\\#]*)?$/.test(next) ? next : "/app";
  }
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef(false);

  useEffect(() => {
    fetch("/backend/v1/auth/me", { cache: "no-store" })
      .then(r => {
        if (r.ok) router.replace(destination());
      })
      .catch(() => {});
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (pending.current) return;
    if (signup && password !== confirm) {
      setError("Your passwords do not match.");
      return;
    }
    pending.current = true;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`/backend/v1/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : response.status === 422
            ? "Enter a valid email and a password between 12 and 128 characters."
            : "We couldn’t connect to AI Mohalla. Please try again."
        );
      }
      router.replace(destination());
    } catch (err) {
      setError(
        err instanceof TypeError
          ? "We couldn’t reach AI Mohalla. Check your connection and try again."
          : err instanceof Error
          ? err.message
          : "Please try again."
      );
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="auth-shell">
      <main className="auth-page">
        <Link className="auth-home" href="/">
          <Icon name="home" />← Back to AI Mohalla
        </Link>
        <section className="auth-card" aria-labelledby="auth-title">
          <span className="eyebrow">
            <span className="status-dot" />
            {signup ? "CREATE ACCOUNT · FREE STARTER CREDITS" : "SIGN IN TO WORKSPACE"}
          </span>
          <h1 id="auth-title">
            {signup ? (
              <>
                Build with<br />
                <em>every AI capability.</em>
              </>
            ) : (
              <>
                Welcome<br />
                <em>back to Mohalla.</em>
              </>
            )}
          </h1>
          <p>
            {signup
              ? "Start with 100 monthly starter credits across Chat Mode, Developer Mode, and templates."
              : "Sign in to access your Chat sessions, workflows, and execution history."}
          </p>
          <form onSubmit={submit} aria-busy={busy}>
            <label htmlFor="email">Email address</label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              required
              maxLength={254}
              placeholder="you@company.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              disabled={busy}
            />
            <label htmlFor="password">Password</label>
            <div className="password-field">
              <input
                id="password"
                type={visible ? "text" : "password"}
                autoComplete={signup ? "new-password" : "current-password"}
                required
                minLength={12}
                maxLength={128}
                aria-describedby="password-hint"
                value={password}
                onChange={e => setPassword(e.target.value)}
                disabled={busy}
              />
              <button
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                aria-pressed={visible}
                onClick={() => setVisible(!visible)}
              >
                {visible ? "Hide" : "Show"}
              </button>
            </div>
            <p id="password-hint" className="auth-hint">
              Use 12–128 characters. Stored using salted scrypt hashing with 7-day HttpOnly sessions.
            </p>
            {signup && (
              <>
                <label htmlFor="confirm">Confirm password</label>
                <input
                  id="confirm"
                  type={visible ? "text" : "password"}
                  autoComplete="new-password"
                  required
                  minLength={12}
                  maxLength={128}
                  value={confirm}
                  onChange={e => setConfirm(e.target.value)}
                  disabled={busy}
                />
              </>
            )}
            {error && (
              <p className="auth-error" role="alert">
                {error}
              </p>
            )}
            <button className="button" type="submit" disabled={busy}>
              {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
            </button>
          </form>
          <p className="auth-switch">
            {signup ? "Already have an account?" : "New to AI Mohalla?"}{" "}
            <a
              href={signup ? "/login" : "/signup"}
              onClick={event => {
                event.preventDefault();
                router.push(`${signup ? "/login" : "/signup"}?next=${encodeURIComponent(destination())}`);
              }}
            >
              {signup ? "Sign in" : "Create an account"}
            </a>
          </p>
        </section>
      </main>
    </div>
  );
}
