"use client";
import { useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";
import { AuthControls } from "../components/auth-controls";
import { ThemePicker, type Theme } from "../components/theme-picker";
import { TaskCacheProvider } from "./task-cache";
import { UsageProvider, useUsage } from "./usage-context";
import { Icon } from "../components/ui-icon";
import { SkeletonLines } from "../components/ui";

function SidebarUsagePill() {
    const { summary, loading } = useUsage();
    if (loading) {
        return (
            <div className="ws-usage-pill" aria-hidden="true">
                <span className="eyebrow">LOADING PLAN…</span>
                <strong>—</strong>
            </div>
        );
    }
    if (!summary) return null;
    return (
        <Link className="ws-usage-pill" href="/app/billing">
            <div className="ws-usage-pill-top">
                <span className="eyebrow">{summary.plan.name.toUpperCase()} PLAN</span>
                <span className="ws-usage-mode">{summary.runtime.provider_mode}</span>
            </div>
            <strong>{summary.credits.total_remaining.toLocaleString()} credits</strong>
            <small>of {summary.credits.monthly_allowance.toLocaleString()} monthly</small>
        </Link>
    );
}

function TopbarModeBadge() {
    const { summary } = useUsage();
    if (!summary) return null;
    return (
        <Link className="ws-topbar-credits" href="/app/billing" title="View usage and billing">
            <Icon name="billing" />
            <span>{summary.credits.total_remaining.toLocaleString()} cr</span>
        </Link>
    );
}

export default function WorkspaceLayout({ children }: {
    children: React.ReactNode;
}) {
    const [ready, setReady] = useState(false);
    const [owner, setOwner] = useState("");
    const [error, setError] = useState("");
    const [theme, setTheme] = useState<Theme>("system");
    const [collapsed, setCollapsed] = useState(false);
    const pathname = usePathname();
    const router = useRouter();
    const drawer = useRef<HTMLDialogElement>(null);
    const menu = useRef<HTMLButtonElement>(null);

    useEffect(() => {
        try {
            const saved = localStorage.getItem("mohalla-theme");
            if (saved === "light" || saved === "dark") setTheme(saved);
            if (localStorage.getItem("mohalla-sidebar-collapsed") === "1") setCollapsed(true);
        } catch {}
        let mounted = true;
        async function checkSession() {
            try {
                const response = await fetch("/backend/v1/auth/me", { cache: "no-store" });
                if (!mounted) return;
                if (response.status === 401) {
                    setReady(false);
                    setOwner("");
                    router.replace(`/login?next=${encodeURIComponent(location.pathname)}`);
                    return;
                }
                if (!response.ok) throw new Error();
                const user = await response.json();
                if (!mounted) return;
                try {
                    const previous = sessionStorage.getItem("mohalla-owner");
                    if (previous && previous !== user.id) {
                        for (const key of ["mohalla-goal-draft", "mohalla-labs-draft", "mohalla-refinement-draft"]) {
                            sessionStorage.removeItem(key);
                        }
                    }
                    sessionStorage.setItem("mohalla-owner", user.id);
                } catch {}
                setOwner(user.id);
                setError("");
                setReady(true);
            } catch {
                if (mounted) setError("We couldn’t check your session. Reload to reconnect.");
            }
        }
        function expiredSession() {
            setReady(false);
            setOwner("");
            router.replace(`/login?next=${encodeURIComponent(location.pathname)}`);
        }
        void checkSession();
        window.addEventListener("mohalla-session-expired", expiredSession);
        window.addEventListener("focus", checkSession);
        return () => {
            mounted = false;
            window.removeEventListener("focus", checkSession);
            window.removeEventListener("mohalla-session-expired", expiredSession);
        };
    }, [router]);

    useEffect(() => {
        drawer.current?.close();
        document.getElementById("workspace-main")?.focus({ preventScroll: true });
    }, [pathname]);

    useEffect(() => {
        const desktop = window.matchMedia("(width > 960px)");
        function closeDrawerOnDesktop() {
            if (desktop.matches) drawer.current?.close();
        }
        desktop.addEventListener("change", closeDrawerOnDesktop);
        return () => desktop.removeEventListener("change", closeDrawerOnDesktop);
    }, []);

    function appearance(value: Theme) {
        setTheme(value);
        document.documentElement.dataset.theme = value;
        try {
            localStorage.setItem("mohalla-theme", value);
        } catch {}
    }

    function toggleCollapse() {
        setCollapsed(prev => {
            const next = !prev;
            try {
                localStorage.setItem("mohalla-sidebar-collapsed", next ? "1" : "0");
            } catch {}
            return next;
        });
    }

    const isChat = pathname === "/app" || pathname.startsWith("/app/tasks");
    const isDeveloper = pathname.startsWith("/app/workflows");
    const isTemplates = pathname.startsWith("/app/templates");
    const isHistory = pathname.startsWith("/app/history");
    const isLabs = pathname.startsWith("/app/labs");
    const isBilling = pathname.startsWith("/app/billing");
    const isSettings = pathname.startsWith("/app/settings");

    const topbarTitle = isDeveloper
        ? "Developer Mode"
        : isTemplates
        ? "Templates"
        : isBilling
        ? "Usage & Billing"
        : isSettings
        ? "Settings"
        : isLabs
        ? "Experiment Labs"
        : pathname.startsWith("/app/tasks/")
        ? "Chat Run"
        : isHistory
        ? "Execution History"
        : "Chat Mode";

    const navigation = (
        <nav aria-label="Workspace">
            <Link href="/app" title="Chat Mode" aria-current={isChat ? "page" : undefined}>
                <Icon name="chat" /><span className="ws-nav-label">Chat</span>
            </Link>
            <Link href="/app/workflows" title="Developer Mode" aria-current={isDeveloper ? "page" : undefined}>
                <Icon name="workflow" /><span className="ws-nav-label">Developer Mode</span>
            </Link>
            <Link href="/app/templates" title="Templates" aria-current={isTemplates ? "page" : undefined}>
                <Icon name="template" /><span className="ws-nav-label">Templates</span>
            </Link>
            <Link href="/app/history" title="Execution History" aria-current={isHistory ? "page" : undefined}>
                <Icon name="history" /><span className="ws-nav-label">History</span>
            </Link>
            <Link href="/app/labs" title="Experiment Labs" aria-current={isLabs ? "page" : undefined}>
                <Icon name="labs" /><span className="ws-nav-label">Experiment Labs</span>
            </Link>
            <div className="ws-nav-divider" role="separator" />
            <Link href="/app/billing" title="Usage & Billing" aria-current={isBilling ? "page" : undefined}>
                <Icon name="billing" /><span className="ws-nav-label">Usage &amp; Billing</span>
            </Link>
            <Link href="/app/settings" title="Settings" aria-current={isSettings ? "page" : undefined}>
                <Icon name="settings" /><span className="ws-nav-label">Settings</span>
            </Link>
            <Link href="/" title="Landing Page">
                <Icon name="home" /><span className="ws-nav-label">Home</span>
            </Link>
        </nav>
    );

    const logo = (
        <Link className="brand" href="/" aria-label="AI Mohalla home">
            <img
                className="logo-light"
                src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-charcoal.svg"
                width="164"
                height="57"
                alt="AI Mohalla"
            />
            <img
                className="logo-dark"
                src="/brand/ai-mohalla-43-option-05-logo-kit/svg/lockup-horizontal-white.svg"
                width="164"
                height="57"
                alt="AI Mohalla"
            />
        </Link>
    );

    const mainContent = ready ? (
        <TaskCacheProvider key={owner}>{children}</TaskCacheProvider>
    ) : error ? (
        <div style={{ maxWidth: 520, margin: "48px auto" }}>
            <p className="ws-error" role="alert">{error}</p>
            <button className="secondary-button" onClick={() => location.reload()}>Reload</button>
        </div>
    ) : (
        <div style={{ maxWidth: 680, margin: "48px auto", padding: "0 20px" }}>
            <SkeletonLines lines={4} />
        </div>
    );

    const body = (
        <div className={`ws-shell ${collapsed ? "is-collapsed" : ""}`}>
            <a className="skip-link" href="#workspace-main">Skip to content</a>
            <aside className="ws-sidebar">
                <div className="ws-sidebar-top">
                    {logo}
                    <button
                        type="button"
                        className="ws-collapse-btn"
                        aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                        aria-pressed={collapsed}
                        title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                        onClick={toggleCollapse}
                    >
                        <Icon name="sidebar" />
                    </button>
                </div>
                {navigation}
                <div className="ws-sidebar-note">
                    {ready && <SidebarUsagePill />}
                    <a
                        className="ws-sidebar-docs"
                        href={process.env.NEXT_PUBLIC_DOCS_URL || "http://localhost:4321"}
                    >
                        <Icon name="info" />Help &amp; documentation
                    </a>
                </div>
            </aside>
            <div className="ws-body">
                <header className="ws-topbar">
                    <button
                        className="ws-menu secondary-button"
                        ref={menu}
                        aria-haspopup="dialog"
                        onClick={() => drawer.current?.showModal()}
                    >
                        <Icon name="menu" />Menu
                    </button>
                    <Link className="ws-home-link" href="/">AI Mohalla</Link>
                    <span className="ws-topbar-title">{topbarTitle}</span>
                    <div className="ws-mode-switch" role="navigation" aria-label="Operating mode">
                        <Link href="/app" aria-current={isChat ? "page" : undefined}>
                            <Icon name="chat" /><span>Chat Mode</span>
                        </Link>
                        <Link href="/app/workflows" aria-current={isDeveloper ? "page" : undefined}>
                            <Icon name="workflow" /><span>Developer Mode</span>
                        </Link>
                    </div>
                    <div className="nav-actions">
                        {ready && <TopbarModeBadge />}
                        <ThemePicker value={theme} onChange={appearance} />
                        <AuthControls />
                    </div>
                </header>
                <main
                    id="workspace-main"
                    className={
                        isDeveloper
                            ? "ws-main ws-main-canvas"
                            : pathname === "/app"
                            ? "ws-main ws-main-chat"
                            : "ws-main"
                    }
                    tabIndex={-1}
                >
                    {mainContent}
                </main>
            </div>
            <dialog
                className="ws-drawer"
                ref={drawer}
                onClose={() => menu.current?.focus()}
                onClick={e => {
                    if (e.target === drawer.current) drawer.current.close();
                }}
            >
                <div>
                    {logo}
                    <button className="secondary-button" onClick={() => drawer.current?.close()}>
                        <Icon name="close" />Close menu
                    </button>
                    {navigation}
                    {ready && <div className="ws-drawer-usage"><SidebarUsagePill /></div>}
                </div>
            </dialog>
        </div>
    );

    return ready ? <UsageProvider key={`usage-${owner}`}>{body}</UsageProvider> : body;
}
