"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";

export function AuthControls() {
  const router = useRouter();
  const [user, setUser] = useState<{ email: string } | null>(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const account = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    function dismiss(event: PointerEvent) {
      if (event.target instanceof Node && !account.current?.contains(event.target)) {
        account.current?.removeAttribute("open");
      }
    }
    document.addEventListener("pointerdown", dismiss);
    return () => document.removeEventListener("pointerdown", dismiss);
  }, []);
  useEffect(() => {
    function refresh() {
      fetch("/backend/v1/auth/me", { cache: "no-store" }).then(async r => {
        if (r.ok) setUser(await r.json()); else if (r.status === 401) setUser(null);
      }).catch(() => {}).finally(() => setReady(true));
    }
    refresh(); window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, []);
  async function logout() {
    setBusy(true); setError("");
    try {
      const r = await fetch("/backend/v1/auth/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      if (!r.ok) throw new Error();
      for (const key of ["mohalla-goal-draft", "mohalla-labs-draft", "mohalla-refinement-draft", "mohalla-owner"]) sessionStorage.removeItem(key);
      router.replace("/");
    } catch { setError("Couldn’t sign out. Try again."); } finally { setBusy(false); }
  }
  if (!ready) return <span className="auth-loading" aria-hidden="true" />;
  if (!user) return <Link className="button small" href="/login">Sign in</Link>;
  return (
    <details className="account" ref={account} onKeyDown={event => {
      if (event.key === "Escape" && event.currentTarget.open) {
        event.stopPropagation();
        event.currentTarget.open = false;
        event.currentTarget.querySelector("summary")?.focus();
      }
    }}>
      <summary className="account-trigger" aria-label="Account">
        {user.email.charAt(0).toUpperCase()}
      </summary>
      <div className="account-panel">
        <p className="account-email">{user.email}</p>
        <button className="text-button" disabled={busy} onClick={logout}>
          {busy ? "Signing out…" : "Sign out"}
        </button>
        {error && <p role="alert">{error}</p>}
      </div>
    </details>
  );
}
