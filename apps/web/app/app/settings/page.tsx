"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api, Heading, Notice } from "../client";
import { type Theme } from "../../components/theme-picker";
import {
    ProviderLogo,
    SelectionTile,
    SkeletonLines,
    StatusIndicator,
    useToast,
    providerLabel,
} from "../../components/ui";
import { Icon } from "../../components/ui-icon";

type RuntimeStatus = {
    app_env: string;
    provider_mode: string;
    payment_mode: string;
    providers: Record<string, boolean>;
    workflow_limits: Record<string, number>;
    payment_gateway_configured: boolean;
};

const THEME_CHOICES: { value: Theme; title: string; subtitle: string; desc: string; icon: "system" | "light" | "dark" }[] = [
    {
        value: "system",
        title: "System",
        subtitle: "Automatic",
        desc: "Syncs seamlessly with your OS light/dark appearance.",
        icon: "system",
    },
    {
        value: "light",
        title: "Light",
        subtitle: "Alabaster & Pine",
        desc: "Crisp daylight palette designed for long sessions.",
        icon: "light",
    },
    {
        value: "dark",
        title: "Dark",
        subtitle: "Obsidian Pine",
        desc: "Calibrated low-glare surfaces for focused engineering.",
        icon: "dark",
    },
];

export default function SettingsPage() {
    const [email, setEmail] = useState("");
    const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);
    const [theme, setTheme] = useState<Theme>("system");
    const [error, setError] = useState("");
    const { pushToast } = useToast();

    useEffect(() => {
        try {
            const saved = localStorage.getItem("mohalla-theme");
            if (saved === "light" || saved === "dark") setTheme(saved);
        } catch {}
        Promise.all([
            api<{ email: string }>("/auth/me"),
            api<RuntimeStatus>("/runtime/status"),
        ])
            .then(([user, status]) => {
                setEmail(user.email);
                setRuntime(status);
            })
            .catch(err => setError(err instanceof Error ? err.message : "Could not load settings."));
    }, []);

    function changeTheme(value: Theme) {
        setTheme(value);
        document.documentElement.dataset.theme = value;
        try {
            localStorage.setItem("mohalla-theme", value);
        } catch {}
        pushToast(`Switched appearance to ${value}.`, "success");
    }

    return (
        <>
            <Heading
                eyebrow="SETTINGS"
                title="Account & workspace configuration."
                description="Choose your preferred workspace appearance and inspect backend orchestration runtime modes. Provider API keys and payment secrets remain strictly on the server."
            />
            <Notice error={error} />

            <div className="settings-grid">
                <section className="ws-card">
                    <span className="eyebrow">ACCOUNT &amp; APPEARANCE</span>
                    <h2>Profile &amp; Theme</h2>
                    <dl className="ws-metadata" style={{ marginBottom: 20 }}>
                        <div>
                            <dt>Signed-in email</dt>
                            <dd>{email || "Loading…"}</dd>
                        </div>
                        <div>
                            <dt>Session security</dt>
                            <dd>7-day HttpOnly cookie session</dd>
                        </div>
                    </dl>

                    <label id="settings-theme-label" style={{ marginBottom: 10 }}>
                        Workspace appearance
                    </label>
                    <div className="ui-tile-grid cols-3" role="group" aria-labelledby="settings-theme-label">
                        {THEME_CHOICES.map(choice => (
                            <SelectionTile
                                key={choice.value}
                                compact
                                selected={theme === choice.value}
                                onSelect={() => changeTheme(choice.value)}
                                icon={choice.icon}
                                title={choice.title}
                                subtitle={choice.subtitle}
                                description={choice.desc}
                            />
                        ))}
                    </div>
                </section>

                <section className="ws-card">
                    <span className="eyebrow">RUNTIME STATUS</span>
                    <h2>Orchestration Environment</h2>
                    {!runtime ? (
                        <SkeletonLines lines={5} />
                    ) : (
                        <>
                            <dl className="ws-metadata">
                                <div>
                                    <dt>Environment</dt>
                                    <dd>{runtime.app_env}</dd>
                                </div>
                                <div>
                                    <dt>Provider mode</dt>
                                    <dd>{runtime.provider_mode}</dd>
                                </div>
                                <div>
                                    <dt>Payment mode</dt>
                                    <dd>{runtime.payment_mode}</dd>
                                </div>
                                <div>
                                    <dt>Workflow iteration cap</dt>
                                    <dd className="tabular">
                                        {runtime.workflow_limits.max_iterations} loops · {runtime.workflow_limits.max_execution_seconds}s max
                                    </dd>
                                </div>
                            </dl>
                            <h3 className="settings-subhead">Configured Adapters</h3>
                            <ul className="settings-provider-list">
                                {Object.entries(runtime.providers).map(([key, configured]) => (
                                    <li key={key}>
                                        <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                            <ProviderLogo provider={key} />
                                            <strong>{providerLabel(key)}</strong>
                                        </span>
                                        <StatusIndicator value={configured ? "active" : "pending"} />
                                    </li>
                                ))}
                                <li>
                                    <span style={{ display: "flex", alignItems: "center", gap: 10 }}>
                                        <span className="ui-provider-logo is-neutral" aria-hidden="true">
                                            <Icon name="billing" />
                                        </span>
                                        <strong>Razorpay Gateway</strong>
                                    </span>
                                    <StatusIndicator value={runtime.payment_gateway_configured ? "active" : "proposed"} />
                                </li>
                            </ul>
                        </>
                    )}
                    <div className="ws-actions">
                        <Link className="secondary-button" href="/app/billing">
                            <Icon name="billing" />View Usage &amp; Billing
                        </Link>
                    </div>
                </section>
            </div>
        </>
    );
}
