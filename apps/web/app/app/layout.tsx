"use client";
import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { AuthControls } from "../components/auth-controls";
import { ThemePicker, type Theme } from "../components/theme-picker";
import { Icon } from "../components/ui-icon";
export default function WorkspaceLayout({ children }: {
    children: React.ReactNode;
}) {
    const [ready, setReady] = useState(false);
    const [error, setError] = useState("");
    const [theme, setTheme] = useState<Theme>("system");
    const pathname = usePathname();
    const drawer = useRef<HTMLDialogElement>(null);
    const menu = useRef<HTMLButtonElement>(null);
    useEffect(() => { try {
        const saved = localStorage.getItem("mohalla-theme");
        if (saved === "light" || saved === "dark")
            setTheme(saved);
    }
    catch { } ; fetch("/backend/v1/auth/me", { cache: "no-store" }).then(async (r) => { if (r.status === 401) {
        location.replace(`/login?next=${encodeURIComponent(location.pathname)}`);
        return;
    } if (!r.ok)
        throw new Error(); const user = await r.json(); try {
        const previous = sessionStorage.getItem("mohalla-owner");
        if (previous && previous !== user.id) {
            for (const k of ["mohalla-goal-draft", "mohalla-labs-draft"])
                sessionStorage.removeItem(k);
        }
        sessionStorage.setItem("mohalla-owner", user.id);
    }
    catch { } setReady(true); }).catch(() => setError("We couldn’t check your session. Reload to reconnect.")); }, []);
    useEffect(() => { drawer.current?.close(); }, [pathname]);
    function appearance(value: Theme) { setTheme(value); document.documentElement.dataset.theme = value; try {
        localStorage.setItem("mohalla-theme", value);
    }
    catch { } }
    const navigation = <nav aria-label="Workspace"><Link href="/app" aria-current={pathname === "/app" ? "page" : undefined}><Icon name="plus"/>New task</Link><Link href="/app/history" aria-current={pathname.includes("history") || pathname.includes("tasks/") ? "page" : undefined}><Icon name="text"/>Task history</Link><Link href="/app/labs" aria-current={pathname.includes("labs") ? "page" : undefined}><Icon name="spark"/>Experiment Labs</Link></nav>;
    const logo = <Link className="brand" href="/" aria-label="AI Mohalla home"><img className="logo-light" src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-charcoal.svg" width="180" height="63" alt="AI Mohalla"/><img className="logo-dark" src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-white.svg" width="180" height="63" alt="AI Mohalla"/></Link>;
    return <div className="ws-shell"><a className="skip-link" href="#workspace-main">Skip to content</a><aside className="ws-sidebar">{logo}{navigation}<div className="ws-sidebar-note"><span className="eyebrow">BUILT AROUND YOUR GOAL</span><p>One place to do the work.<br />Room to explore how.</p><a href={(process.env.NEXT_PUBLIC_DOCS_URL || "http://localhost:4321")}>Help & documentation ↗</a></div></aside><div className="ws-body"><header className="ws-topbar"><button className="ws-menu secondary-button" ref={menu} aria-haspopup="dialog" onClick={() => drawer.current?.showModal()}><Icon name="menu"/>Menu</button><span className="ws-topbar-title">{pathname.includes("labs") ? "Experiment Labs" : "Workspace"}</span><div className="nav-actions"><ThemePicker value={theme} onChange={appearance}/><AuthControls /></div></header><main id="workspace-main" className="ws-main" tabIndex={-1}>{ready ? children : error ? <p role="alert">{error} <button className="secondary-button" onClick={() => location.reload()}>Reload</button></p> : <p role="status">Opening your workspace…</p>}</main></div><dialog className="ws-drawer" ref={drawer} onClose={() => menu.current?.focus()} onClick={e => { if (e.target === drawer.current)
        drawer.current.close(); }}><div>{logo}<button className="secondary-button" onClick={() => drawer.current?.close()}>Close menu</button>{navigation}</div></dialog></div>;
}
