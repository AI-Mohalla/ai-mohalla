"use client";

import {
    createContext,
    useCallback,
    useContext,
    useEffect,
    useState,
    type ReactNode,
} from "react";
import { Icon, type IconName } from "./ui-icon";

export function providerLabel(providerKey: string): string {
    const key = providerKey.toLowerCase();
    if (key.includes("openai")) return "OpenAI";
    if (key.includes("anthropic")) return "Anthropic";
    if (key.includes("gemini") || key.includes("google")) return "Gemini";
    if (key === "groq") return "Groq";
    if (key.includes("ollama")) return "Local Ollama";
    if (key === "mock") return "Sandbox Mock";
    return providerKey;
}

// Brand-mark sources and licenses are documented in apps/web/THIRD_PARTY_NOTICES.md.
export function ProviderLogo({ provider, className = "" }: { provider: string; className?: string }) {
    const key = provider.toLowerCase();
    if (key.includes("ollama")) {
        return (
            <span className={`ui-provider-logo is-ollama ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
                    <rect x="4" y="4" width="16" height="16" rx="4" />
                    <circle cx="9.5" cy="10.5" r="1.2" fill="currentColor" stroke="none" />
                    <circle cx="14.5" cy="10.5" r="1.2" fill="currentColor" stroke="none" />
                    <path d="M9 15c1 1 5 1 6 0" />
                </svg>
            </span>
        );
    }
    if (key.includes("anthropic")) {
        return (
            <span className={`ui-provider-logo is-anthropic ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                    <path d="M17.3041 3.541h-3.6718l6.696 16.918H24Zm-10.6082 0L0 20.459h3.7442l1.3693-3.5527h7.0052l1.3693 3.5528h3.7442L10.5363 3.5409Zm-.3712 10.2232 2.2914-5.9456 2.2914 5.9456Z" />
                </svg>
            </span>
        );
    }
    if (key.includes("gemini") || key.includes("google")) {
        return (
            <span className={`ui-provider-logo is-gemini ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                    <path d="M20.616 10.835a14.147 14.147 0 0 1-4.45-3.001 14.111 14.111 0 0 1-3.678-6.452.503.503 0 0 0-.975 0 14.134 14.134 0 0 1-3.679 6.452 14.155 14.155 0 0 1-4.45 3.001c-.65.28-1.318.505-2.002.678a.502.502 0 0 0 0 .975c.684.172 1.35.397 2.002.677a14.147 14.147 0 0 1 4.45 3.001 14.112 14.112 0 0 1 3.679 6.453.502.502 0 0 0 .975 0c.172-.685.397-1.351.677-2.003a14.145 14.145 0 0 1 3.001-4.45 14.113 14.113 0 0 1 6.453-3.678.503.503 0 0 0 0-.975 13.245 13.245 0 0 1-2.003-.678Z" />
                </svg>
            </span>
        );
    }
    if (key.includes("openai")) {
        return (
            <span className={`ui-provider-logo is-openai ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                    <path d="M9.205 8.658v-2.26c0-.19.072-.333.238-.428l4.543-2.616c.619-.357 1.356-.523 2.117-.523 2.854 0 4.662 2.212 4.662 4.566 0 .167 0 .357-.024.547l-4.71-2.759a.797.797 0 0 0-.856 0l-5.97 3.473Zm10.609 8.8V12.06c0-.333-.143-.57-.429-.737l-5.97-3.473 1.95-1.118a.433.433 0 0 1 .476 0l4.543 2.617c1.309.76 2.189 2.378 2.189 3.948 0 1.808-1.07 3.473-2.76 4.163ZM7.802 12.703l-1.95-1.142c-.167-.095-.239-.238-.239-.428V5.899c0-2.545 1.95-4.472 4.591-4.472 1 0 1.927.333 2.712.928L8.23 5.067c-.285.166-.428.404-.428.737v6.898ZM12 15.128l-2.795-1.57v-3.33L12 8.658l2.795 1.57v3.33L12 15.128Zm1.796 7.23c-1 0-1.927-.332-2.712-.927l4.686-2.712c.285-.166.428-.404.428-.737v-6.898l1.974 1.142c.167.095.238.238.238.428v5.233c0 2.545-1.974 4.472-4.614 4.472Zm-5.637-5.303-4.544-2.617c-1.308-.761-2.188-2.378-2.188-3.948A4.482 4.482 0 0 1 4.21 6.327v5.423c0 .333.143.571.428.738l5.947 3.449-1.95 1.118a.432.432 0 0 1-.476 0Zm-.262 3.9c-2.688 0-4.662-2.021-4.662-4.519 0-.19.024-.38.047-.57l4.686 2.71c.286.167.571.167.856 0l5.97-3.448v2.26c0 .19-.07.333-.237.428l-4.543 2.616c-.619.357-1.356.523-2.117.523Zm5.899 2.83a5.947 5.947 0 0 0 5.827-4.756C22.287 18.339 24 15.84 24 13.296c0-1.665-.713-3.282-1.998-4.448.119-.5.19-.999.19-1.498 0-3.401-2.759-5.947-5.946-5.947-.642 0-1.26.095-1.88.31A5.962 5.962 0 0 0 10.205 0a5.947 5.947 0 0 0-5.827 4.757C1.713 5.447 0 7.945 0 10.49c0 1.666.713 3.283 1.998 4.448-.119.5-.19 1-.19 1.499 0 3.401 2.759 5.946 5.946 5.946.642 0 1.26-.095 1.88-.309a5.96 5.96 0 0 0 4.162 1.713Z" />
                </svg>
            </span>
        );
    }
    if (key === "groq") {
        return (
            <span className={`ui-provider-logo is-groq ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                    <path d="M12.036 2c-3.853-.035-7 3-7.036 6.781-.035 3.782 3.055 6.872 6.908 6.907h2.42v-2.566h-2.292c-2.407.028-4.38-1.866-4.408-4.23-.029-2.362 1.901-4.298 4.308-4.326h.1c2.407 0 4.358 1.915 4.365 4.278v6.305c0 2.342-1.944 4.25-4.323 4.279a4.375 4.375 0 0 1-3.033-1.252l-1.851 1.818A7 7 0 0 0 12.029 22h.092c3.803-.056 6.858-3.083 6.879-6.816v-6.5C18.907 4.963 15.817 2 12.036 2Z" />
                </svg>
            </span>
        );
    }
    if (key === "razorpay") {
        return (
            <span className={`ui-provider-logo is-razorpay ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                    <path d="m22.436 0-11.91 7.773-1.174 4.276 6.625-4.297L11.65 24h4.391l6.395-24ZM14.26 10.098 3.389 17.166 1.564 24h9.008l3.688-13.902Z" />
                </svg>
            </span>
        );
    }
    return (
        <span className={`ui-provider-logo is-neutral ${className}`} aria-hidden="true">
            <Icon name="cpu" />
        </span>
    );
}

export type BadgeTone = "neutral" | "brand" | "success" | "warning" | "error" | "info";

export function Badge({
    children,
    tone = "neutral",
    className = "",
}: {
    children: ReactNode;
    tone?: BadgeTone;
    className?: string;
}) {
    return <span className={`ui-badge ui-badge-${tone} ${className}`}>{children}</span>;
}

export function StatusIndicator({ value }: { value: string }) {
    const normalized = (value || "pending").toLowerCase();
    return (
        <span className={`ws-status status-${normalized}`}>
            <span className="ws-status-dot" aria-hidden="true" />
            {normalized.replaceAll("_", " ")}
        </span>
    );
}

export type SelectionTileProps = {
    selected: boolean;
    onSelect: () => void;
    title: string;
    subtitle?: string;
    description?: string;
    provider?: string;
    icon?: IconName;
    badges?: string[];
    disabled?: boolean;
    compact?: boolean;
    className?: string;
};

export function SelectionTile({
    selected,
    onSelect,
    title,
    subtitle,
    description,
    provider,
    icon,
    badges = [],
    disabled = false,
    compact = false,
    className = "",
}: SelectionTileProps) {
    return (
        <button
            type="button"
            disabled={disabled}
            aria-pressed={selected}
            onClick={onSelect}
            className={`ui-tile ${selected ? "is-selected" : ""} ${compact ? "is-compact" : ""} ${className}`}
        >
            <span className="ui-tile-check" aria-hidden="true">
                <Icon name="check" />
            </span>

            <div className="ui-tile-head">
                {provider ? (
                    <ProviderLogo provider={provider} />
                ) : icon ? (
                    <span className="ui-provider-logo is-neutral" aria-hidden="true">
                        <Icon name={icon} />
                    </span>
                ) : null}
                <div className="ui-tile-titles">
                    <strong>{title}</strong>
                    {subtitle && <span className="ui-tile-sub">{subtitle}</span>}
                </div>
            </div>

            {description && <p className="ui-tile-desc">{description}</p>}

            {badges.length > 0 && (
                <div className="ui-tile-meta">
                    {badges.map((tag, i) => (
                        <span className="ui-tile-tag" key={`${tag}-${i}`}>
                            {tag}
                        </span>
                    ))}
                </div>
            )}
        </button>
    );
}

export type TileModelItem = {
    id: string;
    name: string;
    provider_key: string;
    model_id: string;
    description?: string;
    cost_tier?: number;
    quality_tier?: number;
    latency_tier?: number;
    min_plan_tier?: string;
    avg_latency_ms?: number | null;
    provider_configured?: boolean;
    credential_source?: string;
};

export function ModelTileSelector({
    models,
    selectedId,
    onSelect,
    compact = false,
    columns = 2,
    emptyLabel = "No models available.",
}: {
    models: TileModelItem[];
    selectedId: string;
    onSelect: (model: TileModelItem) => void;
    compact?: boolean;
    columns?: 1 | 2 | 3;
    emptyLabel?: string;
}) {
    if (!models.length) {
        return <p className="ws-help">{emptyLabel}</p>;
    }
    return (
        <div className={`ui-tile-grid cols-${columns}`} role="group" aria-label="Model selection">
            {models.map(m => {
                const badges: string[] = [];
                if (m.quality_tier) badges.push(`Q${m.quality_tier}`);
                if (m.latency_tier === 1) badges.push("Fast");
                else if (m.latency_tier === 2) badges.push("Balanced");
                else if (m.latency_tier === 3) badges.push("Deep");
                if (m.cost_tier === 1) badges.push("$ Low cost");
                else if (m.cost_tier === 2) badges.push("$$ Standard");
                else if (m.cost_tier === 3) badges.push("$$$ Premium");
                if (m.min_plan_tier && m.min_plan_tier !== "free") {
                    badges.push(`${m.min_plan_tier.toUpperCase()}`);
                }
                if (m.credential_source === "byok") badges.push("BYOK");
                else if (m.credential_source === "local") badges.push("Local");
                else if (m.credential_source === "server") badges.push("Live");
                else if (m.credential_source === "mock") badges.push("Mock");
                return (
                    <SelectionTile
                        key={m.id}
                        compact={compact}
                        selected={selectedId === m.id}
                        onSelect={() => onSelect(m)}
                        provider={m.provider_key}
                        title={m.name}
                        subtitle={`${providerLabel(m.provider_key)} · ${m.model_id}`}
                        description={m.description}
                        badges={badges}
                    />
                );
            })}
        </div>
    );
}

export function EmptyState({
    icon = "spark",
    title,
    description,
    action,
}: {
    icon?: IconName;
    title: string;
    description: string;
    action?: ReactNode;
}) {
    return (
        <div className="ws-card ui-empty">
            <span className="ui-empty-icon" aria-hidden="true">
                <Icon name={icon} />
            </span>
            <h2>{title}</h2>
            <p>{description}</p>
            {action && <div className="ui-empty-actions">{action}</div>}
        </div>
    );
}

export function SkeletonLines({ lines = 3 }: { lines?: number }) {
    return (
        <div className="ui-skeleton-wrap" role="status" aria-label="Loading">
            {Array.from({ length: lines }).map((_, idx) => (
                <div className="ui-skeleton-line" key={idx} style={{ width: idx === lines - 1 ? "64%" : "100%" }} />
            ))}
        </div>
    );
}

export function Modal({
    open,
    onClose,
    title,
    eyebrow,
    children,
}: {
    open: boolean;
    onClose: () => void;
    title: string;
    eyebrow?: string;
    children: ReactNode;
}) {
    useEffect(() => {
        if (!open) return;
        function handleKey(e: KeyboardEvent) {
            if (e.key === "Escape") onClose();
        }
        window.addEventListener("keydown", handleKey);
        return () => window.removeEventListener("keydown", handleKey);
    }, [open, onClose]);

    if (!open) return null;
    return (
        <div className="ui-modal-backdrop" onClick={e => { if (e.target === e.currentTarget) onClose(); }}>
            <section className="ws-card ui-modal" role="dialog" aria-modal="true" aria-label={title}>
                <div className="ws-between">
                    <div>
                        {eyebrow && <span className="eyebrow">{eyebrow}</span>}
                        <h2>{title}</h2>
                    </div>
                    <button type="button" className="secondary-button" onClick={onClose}>
                        <Icon name="close" />Close
                    </button>
                </div>
                <div className="ui-modal-body">{children}</div>
            </section>
        </div>
    );
}

type ToastTone = "info" | "success" | "error";
type ToastItem = { id: string; message: string; tone: ToastTone };

const ToastContext = createContext<{
    pushToast: (message: string, tone?: ToastTone) => void;
}>({ pushToast: () => {} });

export function ToastProvider({ children }: { children: ReactNode }) {
    const [toasts, setToasts] = useState<ToastItem[]>([]);

    const pushToast = useCallback((message: string, tone: ToastTone = "info") => {
        const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        setToasts(prev => [...prev.slice(-3), { id, message, tone }]);
        setTimeout(() => {
            setToasts(prev => prev.filter(t => t.id !== id));
        }, 3800);
    }, []);

    return (
        <ToastContext.Provider value={{ pushToast }}>
            {children}
            <div className="ui-toast-stack" aria-live="polite" aria-atomic="true">
                {toasts.map(t => (
                    <div key={t.id} className={`ui-toast ui-toast-${t.tone}`} role="status">
                        <Icon name={t.tone === "success" ? "checkCircle" : t.tone === "error" ? "alert" : "info"} />
                        <span>{t.message}</span>
                        <button
                            type="button"
                            className="ui-toast-close"
                            aria-label="Dismiss notification"
                            onClick={() => setToasts(prev => prev.filter(item => item.id !== t.id))}
                        >
                            <Icon name="close" />
                        </button>
                    </div>
                ))}
            </div>
        </ToastContext.Provider>
    );
}

export function useToast() {
    return useContext(ToastContext);
}
