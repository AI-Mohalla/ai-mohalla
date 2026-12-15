"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, Heading, Notice } from "../client";
import type { Theme } from "../../components/theme-toggle";
import { useTheme } from "../../components/theme-context";
import {
    Badge,
    ProviderLogo,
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

type CustomModelSpec = {
    model_id: string;
    name?: string | null;
};

type ProviderConfigItem = {
    provider_key: string;
    has_byok_key: boolean;
    key_hint: string | null;
    base_url: string | null;
    custom_models: CustomModelSpec[];
    is_enabled: boolean;
    validation_status: "unverified" | "validated" | "failed" | string;
    last_error: string | null;
    last_validated_at: string | null;
    server_configured: boolean;
    effective_source: "byok" | "local" | "server" | "mock" | string;
    default_test_model: string | null;
};

type OllamaDiscoveredModel = {
    name: string;
    parameter_size?: string;
    family?: string;
    size_bytes?: number | null;
};

const THEME_CHOICES: { value: Theme; title: string; description: string }[] = [
    {
        value: "system",
        title: "System",
        description: "Match device",
    },
    {
        value: "light",
        title: "Light",
        description: "Soft, bright surfaces",
    },
    {
        value: "dark",
        title: "Dark",
        description: "Low-glare surfaces",
    },
];

function validationIndicator(status: string): string {
    if (status === "validated") return "active";
    if (status === "failed") return "failed";
    return "pending";
}

function sourceBadge(source: string): { label: string; tone: "brand" | "success" | "neutral" | "info" } {
    if (source === "byok") return { label: "BYOK Live", tone: "brand" };
    if (source === "local") return { label: "Local Live", tone: "success" };
    if (source === "server") return { label: "Server Live", tone: "info" };
    return { label: "Sandbox Mock", tone: "neutral" };
}

export default function SettingsPage() {
    const [email, setEmail] = useState("");
    const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);
    const [configs, setConfigs] = useState<ProviderConfigItem[]>([]);
    const [loadingProviders, setLoadingProviders] = useState(true);
    const { theme, setTheme } = useTheme();
    const [error, setError] = useState("");

    // Per-provider draft form state
    const [apiKeyDrafts, setApiKeyDrafts] = useState<Record<string, string>>({});
    const [baseUrlDrafts, setBaseUrlDrafts] = useState<Record<string, string>>({});
    const [busyKey, setBusyKey] = useState<string>("");
    const [probeNotes, setProbeNotes] = useState<Record<string, string>>({});

    // Local Ollama state
    const [ollamaEnabled, setOllamaEnabled] = useState(false);
    const [ollamaUrl, setOllamaUrl] = useState("http://127.0.0.1:11434");
    const [ollamaModels, setOllamaModels] = useState<string[]>([]);
    const [discoveredOllama, setDiscoveredOllama] = useState<OllamaDiscoveredModel[]>([]);
    const [discoveringOllama, setDiscoveringOllama] = useState(false);
    const [manualOllamaModel, setManualOllamaModel] = useState("");

    const { pushToast } = useToast();

    const refreshProvidersAndRuntime = useCallback(async () => {
        const [status, providerRes] = await Promise.all([
            api<RuntimeStatus>("/runtime/status"),
            api<{ provider_mode: string; providers: ProviderConfigItem[] }>("/providers/configs"),
        ]);
        setRuntime(status);
        setConfigs(providerRes.providers);
        const urls: Record<string, string> = {};
        for (const item of providerRes.providers) {
            if (item.provider_key === "ollama") {
                setOllamaEnabled(item.is_enabled);
                setOllamaUrl(item.base_url || "http://127.0.0.1:11434");
                setOllamaModels(
                    (item.custom_models || [])
                        .map(m => m.model_id)
                        .filter(Boolean),
                );
            } else if (item.base_url) {
                urls[item.provider_key] = item.base_url;
            }
        }
        setBaseUrlDrafts(prev => ({ ...urls, ...prev }));
    }, []);

    useEffect(() => {
        Promise.all([api<{ email: string }>("/auth/me"), refreshProvidersAndRuntime()])
            .then(([user]) => {
                setEmail(user.email);
            })
            .catch(err => setError(err instanceof Error ? err.message : "Could not load settings."))
            .finally(() => setLoadingProviders(false));
    }, [refreshProvidersAndRuntime]);

    function changeTheme(value: Theme) {
        setTheme(value);
        pushToast(`Switched appearance to ${value}.`, "success");
    }

    async function saveCloudProvider(providerKey: string) {
        const draftKey = (apiKeyDrafts[providerKey] || "").trim();
        const draftUrl = (baseUrlDrafts[providerKey] || "").trim();
        setBusyKey(`save:${providerKey}`);
        setError("");
        try {
            await api<ProviderConfigItem>(`/providers/configs/${providerKey}`, {
                method: "PUT",
                body: JSON.stringify({
                    api_key: draftKey || undefined,
                    base_url: draftUrl || "",
                    is_enabled: true,
                }),
            });
            setApiKeyDrafts(prev => ({ ...prev, [providerKey]: "" }));
            await refreshProvidersAndRuntime();
            pushToast(`${providerLabel(providerKey)} credential saved securely.`, "success");
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Could not save provider credential.";
            setError(msg);
            pushToast(msg, "error");
        } finally {
            setBusyKey("");
        }
    }

    async function validateProvider(providerKey: string) {
        const draftKey = (apiKeyDrafts[providerKey] || "").trim();
        const draftUrl = providerKey === "ollama" ? ollamaUrl.trim() : (baseUrlDrafts[providerKey] || "").trim();
        const testModel = providerKey === "ollama" ? ollamaModels[0] || undefined : undefined;
        setBusyKey(`validate:${providerKey}`);
        setError("");
        try {
            const res = await api<{
                valid: boolean;
                probe: { valid: boolean; model_id?: string; sample?: string };
                config: ProviderConfigItem;
            }>(`/providers/configs/${providerKey}/validate`, {
                method: "POST",
                body: JSON.stringify({
                    api_key: draftKey || undefined,
                    base_url: draftUrl || undefined,
                    test_model_id: testModel,
                }),
            });
            setProbeNotes(prev => ({
                ...prev,
                [providerKey]: `Verified ${res.probe.model_id || ""}: "${res.probe.sample || "OK"}"`,
            }));
            await refreshProvidersAndRuntime();
            pushToast(`${providerLabel(providerKey)} live inference verified.`, "success");
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Validation probe failed.";
            await refreshProvidersAndRuntime().catch(() => {});
            setError(msg);
            pushToast(msg, "error");
        } finally {
            setBusyKey("");
        }
    }

    async function removeProvider(providerKey: string) {
        setBusyKey(`delete:${providerKey}`);
        setError("");
        try {
            const res = await fetch(`/backend/v1/providers/configs/${providerKey}`, {
                method: "DELETE",
                headers: { "Content-Type": "application/json" },
            });
            if (!res.ok) {
                throw new Error("Could not remove provider key.");
            }
            setApiKeyDrafts(prev => ({ ...prev, [providerKey]: "" }));
            setBaseUrlDrafts(prev => ({ ...prev, [providerKey]: "" }));
            setProbeNotes(prev => {
                const next = { ...prev };
                delete next[providerKey];
                return next;
            });
            await refreshProvidersAndRuntime();
            pushToast(`Removed saved ${providerLabel(providerKey)} configuration.`, "info");
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Could not remove provider.";
            setError(msg);
            pushToast(msg, "error");
        } finally {
            setBusyKey("");
        }
    }

    async function discoverOllamaModels() {
        setDiscoveringOllama(true);
        setError("");
        try {
            const qs = ollamaUrl.trim() ? `?base_url=${encodeURIComponent(ollamaUrl.trim())}` : "";
            const res = await api<{ base_url: string; models: OllamaDiscoveredModel[] }>(
                `/providers/ollama/models${qs}`,
            );
            setDiscoveredOllama(res.models);
            if (res.models.length > 0 && ollamaModels.length === 0) {
                setOllamaModels([res.models[0].name]);
            }
            pushToast(`Found ${res.models.length} local Ollama model(s).`, "success");
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Could not reach local Ollama.";
            setError(msg);
            pushToast(msg, "error");
        } finally {
            setDiscoveringOllama(false);
        }
    }

    function toggleOllamaModel(name: string) {
        setOllamaModels(prev =>
            prev.includes(name) ? prev.filter(item => item !== name) : [...prev, name],
        );
    }

    function addManualOllamaModel() {
        const cleaned = manualOllamaModel.trim();
        if (!cleaned) return;
        if (!ollamaModels.includes(cleaned)) {
            setOllamaModels(prev => [...prev, cleaned]);
        }
        setManualOllamaModel("");
    }

    async function saveOllamaConfig(enableOverride?: boolean) {
        setBusyKey("save:ollama");
        setError("");
        try {
            const enabled = enableOverride ?? ollamaEnabled;
            await api<ProviderConfigItem>("/providers/configs/ollama", {
                method: "PUT",
                body: JSON.stringify({
                    base_url: ollamaUrl.trim() || "http://127.0.0.1:11434",
                    custom_models: ollamaModels.map(id => ({ model_id: id, name: id })),
                    is_enabled: enabled,
                }),
            });
            setOllamaEnabled(enabled);
            await refreshProvidersAndRuntime();
            pushToast("Local Ollama configuration saved.", "success");
        } catch (err) {
            const msg = err instanceof Error ? err.message : "Could not save Ollama config.";
            setError(msg);
            pushToast(msg, "error");
        } finally {
            setBusyKey("");
        }
    }

    const cloudProviders = configs.filter(c => c.provider_key !== "ollama");
    const ollamaConfig = configs.find(c => c.provider_key === "ollama");
    const mergedOllamaChoices = Array.from(
        new Set([
            ...discoveredOllama.map(d => d.name),
            ...ollamaModels,
        ]),
    );

    return (
        <>
            <Heading
                eyebrow="SETTINGS"
                title="Account, connected providers & local models."
                description="Connect your own API keys for OpenAI, Anthropic, Gemini, or Groq, or run local models via Ollama. Stored keys are encrypted at rest."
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
                    <div className="settings-theme-options" role="group" aria-labelledby="settings-theme-label">
                        {THEME_CHOICES.map(choice => (
                            <button
                                key={choice.value}
                                type="button"
                                className={`settings-theme-option ${theme === choice.value ? "is-selected" : ""}`}
                                aria-pressed={theme === choice.value}
                                onClick={() => changeTheme(choice.value)}
                            >
                                <span className={`settings-theme-preview is-${choice.value}`} aria-hidden="true">
                                    <span className="settings-theme-preview-lines">
                                        <i />
                                        <i />
                                    </span>
                                    <span className="settings-theme-preview-accent" />
                                </span>
                                <span className="settings-theme-copy">
                                    <strong>{choice.title}</strong>
                                    <span>{choice.description}</span>
                                </span>
                                <span className="settings-theme-check" aria-hidden="true">
                                    <Icon name="check" />
                                </span>
                            </button>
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
                            <h3 className="settings-subhead">Server Adapters</h3>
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
                                        <ProviderLogo provider="razorpay" />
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

            <section className="ws-card settings-vault-section">
                <span className="eyebrow">BYOK &amp; LOCAL INFERENCE</span>
                <h2>Connected AI Providers</h2>
                <p className="ws-help" style={{ marginBottom: 12 }}>
                    User-connected credentials override sandbox mock mode for Chat Mode and Developer Mode workflows, routed privately for your account.
                </p>

                {loadingProviders ? (
                    <SkeletonLines lines={6} />
                ) : (
                    <div className="settings-vault-grid">
                        {cloudProviders.map(item => {
                            const source = sourceBadge(item.effective_source);
                            const isSaving = busyKey === `save:${item.provider_key}`;
                            const isValidating = busyKey === `validate:${item.provider_key}`;
                            const isDeleting = busyKey === `delete:${item.provider_key}`;
                            return (
                                <article className="settings-provider-card" key={item.provider_key}>
                                    <div className="settings-provider-head">
                                        <div className="settings-provider-title">
                                            <ProviderLogo provider={item.provider_key} />
                                            <div>
                                                <h3>{providerLabel(item.provider_key)}</h3>
                                                <span className="settings-provider-hint">
                                                    {item.has_byok_key
                                                        ? `Saved key: ${item.key_hint}`
                                                        : item.server_configured
                                                          ? "Using server environment key"
                                                          : "Not connected yet"}
                                                </span>
                                            </div>
                                        </div>
                                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
                                            <Badge tone={source.tone}>{source.label}</Badge>
                                            <StatusIndicator value={validationIndicator(item.validation_status)} />
                                        </div>
                                    </div>

                                    <div>
                                        <label htmlFor={`byok-key-${item.provider_key}`}>
                                            {item.has_byok_key ? "Replace API key" : "API key"}
                                        </label>
                                        <input
                                            id={`byok-key-${item.provider_key}`}
                                            type="password"
                                            autoComplete="off"
                                            value={apiKeyDrafts[item.provider_key] || ""}
                                            onChange={e =>
                                                setApiKeyDrafts(prev => ({
                                                    ...prev,
                                                    [item.provider_key]: e.target.value,
                                                }))
                                            }
                                            placeholder={
                                                item.has_byok_key
                                                    ? "Enter a new key to replace saved credential"
                                                    : "Paste your provider API key"
                                            }
                                        />
                                    </div>

                                    {item.provider_key !== "groq" && (
                                        <div>
                                            <label htmlFor={`byok-url-${item.provider_key}`}>
                                                Custom HTTPS base URL (optional)
                                            </label>
                                            <input
                                                id={`byok-url-${item.provider_key}`}
                                                type="url"
                                                value={baseUrlDrafts[item.provider_key] ?? ""}
                                                onChange={e =>
                                                    setBaseUrlDrafts(prev => ({
                                                        ...prev,
                                                        [item.provider_key]: e.target.value,
                                                    }))
                                                }
                                                placeholder="Leave blank for official endpoint"
                                            />
                                        </div>
                                    )}

                                    {item.last_error && item.validation_status === "failed" && (
                                        <p className="chat-step-warn">{item.last_error}</p>
                                    )}
                                    {probeNotes[item.provider_key] && (
                                        <p className="ws-help" style={{ color: "var(--olive-deep)" }}>
                                            {probeNotes[item.provider_key]}
                                        </p>
                                    )}

                                    <div className="settings-vault-actions">
                                        <button
                                            type="button"
                                            className="button small"
                                            disabled={!!busyKey || (!apiKeyDrafts[item.provider_key]?.trim() && !item.has_byok_key)}
                                            onClick={() => saveCloudProvider(item.provider_key)}
                                        >
                                            {isSaving ? "Saving…" : "Save Key"}
                                        </button>
                                        <button
                                            type="button"
                                            className="secondary-button small"
                                            disabled={!!busyKey || (!apiKeyDrafts[item.provider_key]?.trim() && !item.has_byok_key && !item.server_configured)}
                                            onClick={() => validateProvider(item.provider_key)}
                                        >
                                            {isValidating ? "Testing…" : "Validate Inference"}
                                        </button>
                                        {item.has_byok_key && (
                                            <button
                                                type="button"
                                                className="secondary-button small"
                                                disabled={!!busyKey}
                                                onClick={() => removeProvider(item.provider_key)}
                                            >
                                                {isDeleting ? "Removing…" : "Remove"}
                                            </button>
                                        )}
                                    </div>
                                </article>
                            );
                        })}

                        <article className="settings-provider-card">
                            <div className="settings-provider-head">
                                <div className="settings-provider-title">
                                    <ProviderLogo provider="ollama" />
                                    <div>
                                        <h3>Local Ollama</h3>
                                        <span className="settings-provider-hint">
                                            Run open-weight models locally on your workstation
                                        </span>
                                    </div>
                                </div>
                                <div style={{ display: "flex", gap: 6, flexWrap: "wrap", justifyContent: "flex-end" }}>
                                    <Badge tone={ollamaEnabled ? "success" : "neutral"}>
                                        {ollamaEnabled ? "Local Live" : "Disabled"}
                                    </Badge>
                                    <StatusIndicator
                                        value={validationIndicator(ollamaConfig?.validation_status || "unverified")}
                                    />
                                </div>
                            </div>

                            <div>
                                <label htmlFor="ollama-base-url">Ollama server URL</label>
                                <div className="settings-ollama-row">
                                    <input
                                        id="ollama-base-url"
                                        type="url"
                                        value={ollamaUrl}
                                        onChange={e => setOllamaUrl(e.target.value)}
                                        placeholder="http://127.0.0.1:11434"
                                    />
                                    <button
                                        type="button"
                                        className="secondary-button small"
                                        disabled={discoveringOllama}
                                        onClick={discoverOllamaModels}
                                    >
                                        {discoveringOllama ? "Scanning…" : "Discover Models"}
                                    </button>
                                </div>
                            </div>

                            <div>
                                <label htmlFor="ollama-manual-model">Selected local models (for Chat &amp; Developer Mode)</label>
                                <div className="settings-ollama-row">
                                    <input
                                        id="ollama-manual-model"
                                        type="text"
                                        value={manualOllamaModel}
                                        onChange={e => setManualOllamaModel(e.target.value)}
                                        placeholder="e.g. llama3.2:3b or qwen2.5-coder:7b"
                                    />
                                    <button
                                        type="button"
                                        className="secondary-button small"
                                        onClick={addManualOllamaModel}
                                    >
                                        Add
                                    </button>
                                </div>
                                {mergedOllamaChoices.length > 0 && (
                                    <div className="settings-chip-list" role="group" aria-label="Ollama models">
                                        {mergedOllamaChoices.map(modelName => {
                                            const selected = ollamaModels.includes(modelName);
                                            const info = discoveredOllama.find(d => d.name === modelName);
                                            return (
                                                <button
                                                    key={modelName}
                                                    type="button"
                                                    aria-pressed={selected}
                                                    className={`settings-chip ${selected ? "is-selected" : ""}`}
                                                    onClick={() => toggleOllamaModel(modelName)}
                                                >
                                                    <Icon name={selected ? "check" : "plus"} />
                                                    <span>{modelName}</span>
                                                    {info?.parameter_size && (
                                                        <span className="settings-provider-hint">({info.parameter_size})</span>
                                                    )}
                                                </button>
                                            );
                                        })}
                                    </div>
                                )}
                            </div>

                            {ollamaConfig?.last_error && ollamaConfig.validation_status === "failed" && (
                                <p className="chat-step-warn">{ollamaConfig.last_error}</p>
                            )}
                            {probeNotes.ollama && (
                                <p className="ws-help" style={{ color: "var(--olive-deep)" }}>
                                    {probeNotes.ollama}
                                </p>
                            )}

                            <div className="settings-vault-actions">
                                <button
                                    type="button"
                                    className="button small"
                                    disabled={!!busyKey}
                                    onClick={() => saveOllamaConfig(true)}
                                >
                                    {busyKey === "save:ollama" ? "Saving…" : "Save & Enable Ollama"}
                                </button>
                                <button
                                    type="button"
                                    className="secondary-button small"
                                    disabled={!!busyKey || ollamaModels.length === 0}
                                    onClick={() => validateProvider("ollama")}
                                >
                                    {busyKey === "validate:ollama" ? "Testing…" : "Test Inference"}
                                </button>
                                {ollamaEnabled && (
                                    <button
                                        type="button"
                                        className="secondary-button small"
                                        disabled={!!busyKey}
                                        onClick={() => saveOllamaConfig(false)}
                                    >
                                        Disable
                                    </button>
                                )}
                            </div>
                        </article>
                    </div>
                )}
            </section>
        </>
    );
}
