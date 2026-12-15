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
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M14.5 5 19 19M9.5 5 5 19M7 14.5h5M13.5 5h2.2" />
                </svg>
            </span>
        );
    }
    if (key.includes("gemini") || key.includes("google")) {
        return (
            <span className={`ui-provider-logo is-gemini ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M12 2.5C12.8 7.9 16.1 11.2 21.5 12c-5.4.8-8.7 4.1-9.5 9.5-.8-5.4-4.1-8.7-9.5-9.5 5.4-.8 8.7-4.1 9.5-9.5Z" />
                </svg>
            </span>
        );
    }
    if (key.includes("openai")) {
        return (
            <span className={`ui-provider-logo is-openai ${className}`} aria-hidden="true">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
                    <circle cx="12" cy="12" r="4" />
                    <path d="M12 3v5M19.8 7.5l-4.3 2.5M19.8 16.5 15.5 14M12 21v-5M4.2 16.5 8.5 14M4.2 7.5l4.3 2.5" />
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
