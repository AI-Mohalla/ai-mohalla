"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, Heading, Notice } from "../client";
import { Icon } from "../../components/ui-icon";
import {
    Badge,
    ProviderLogo,
    SkeletonLines,
    StatusIndicator,
    useToast,
} from "../../components/ui";

type DashboardData = {
    plan: {
        id: string;
        name: string;
        description: string;
        monthly_credits: number;
        price_inr_paise: number;
        features: string[];
        limits: Record<string, unknown>;
    };
    subscription: {
        id: string;
        status: string;
        gateway: string;
        cancel_at_period_end: boolean;
        current_period_start: string;
        current_period_end: string;
    };
    credits: {
        monthly_remaining: number;
        purchased_remaining: number;
        reserved_credits: number;
        total_remaining: number;
        monthly_allowance: number;
        last_reset_at: string;
    };
    usage: {
        total_runs: number;
        total_comparisons: number;
        total_input_tokens: number;
        total_output_tokens: number;
        total_credits_used: number;
    };
    analytics: {
        by_model: { model_id: string; provider_key: string; calls: number; input_tokens: number; output_tokens: number; credits: number }[];
        by_chat: { session_id: string; title: string; turns: number; credits: number }[];
        by_workflow: { workflow_id: string; name: string; executions: number; credits: number }[];
    };
    transactions: {
        id: string;
        tx_type: string;
        amount: number;
        balance_after: number;
        reference_type: string;
        reference_id: string;
        description: string;
        created_at: string;
    }[];
    payments: {
        id: string;
        gateway: string;
        purpose: string;
        reference_id: string;
        gateway_order_id: string | null;
        gateway_payment_id: string | null;
        amount: number;
        currency: string;
        status: string;
        failure_reason: string | null;
        created_at: string;
    }[];
    plans: {
        id: string;
        name: string;
        description: string;
        monthly_credits: number;
        price_inr_paise: number;
        features: string[];
        limits: Record<string, unknown>;
    }[];
    credit_packs: {
        id: string;
        name: string;
        description: string;
        credits: number;
        price_inr_paise: number;
        currency: string;
        expiry_days: number | null;
    }[];
    runtime: {
        provider_mode: string;
        payment_mode: string;
    };
};

type PendingCheckout = {
    payment_id: string;
    gateway: string;
    order_id: string;
    amount: number;
    currency: string;
    is_sandbox: boolean;
    item_name: string;
    credits: number;
    sandbox_checkout?: {
        gateway_payment_id: string;
        gateway_signature: string;
    };
};

function formatPrice(paise: number, currency = "INR") {
    if (paise <= 0) return "Free";
    const major = paise / 100;
    return currency === "INR" ? `₹${major.toLocaleString("en-IN")}` : `${currency} ${major.toLocaleString()}`;
}

export default function BillingPage() {
    const [data, setData] = useState<DashboardData | null>(null);
    const [loading, setLoading] = useState(true);
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState("");
    const [notice, setNotice] = useState("");
    const [checkout, setCheckout] = useState<PendingCheckout | null>(null);
    const [activeTab, setActiveTab] = useState<"analytics" | "ledger" | "payments">("analytics");
    const { pushToast } = useToast();

    const load = useCallback(async () => {
        setLoading(true);
        try {
            const res = await api<DashboardData>("/billing/dashboard");
            setData(res);
            setError("");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not load billing dashboard.");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void load();
    }, [load]);

    async function startPlanCheckout(planId: string) {
        setBusy(true);
        setError("");
        setNotice("");
        try {
            const res = await api<PendingCheckout & { immediate?: boolean; dashboard?: DashboardData }>(
                "/billing/checkout/subscription",
                {
                    method: "POST",
                    body: JSON.stringify({ plan_id: planId }),
                }
            );
            if (res.immediate && res.dashboard) {
                setData(res.dashboard);
                setNotice("Subscription updated.");
                window.dispatchEvent(new Event("mohalla-usage-updated"));
            } else {
                setCheckout(res);
            }
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not start subscription checkout.");
        } finally {
            setBusy(false);
        }
    }

    async function startPackCheckout(packId: string) {
        setBusy(true);
        setError("");
        setNotice("");
        try {
            const res = await api<PendingCheckout>("/billing/checkout/pack", {
                method: "POST",
                body: JSON.stringify({ pack_id: packId }),
            });
            setCheckout(res);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not start credit pack checkout.");
        } finally {
            setBusy(false);
        }
    }

    async function completeCheckout(simulateFailure = false) {
        if (!checkout) return;
        setBusy(true);
        setError("");
        try {
            const verify = await api<{ status: string; dashboard: DashboardData }>("/billing/payments/verify", {
                method: "POST",
                body: JSON.stringify({
                    payment_id: checkout.payment_id,
                    gateway_order_id: checkout.order_id,
                    gateway_payment_id: checkout.sandbox_checkout?.gateway_payment_id || "pay_manual",
                    gateway_signature: checkout.sandbox_checkout?.gateway_signature || "sig_manual",
                    simulate_failure: simulateFailure,
                }),
            });
            setData(verify.dashboard);
            setCheckout(null);
            setNotice(`Payment verified · ${checkout.credits.toLocaleString()} credits applied.`);
            pushToast(`Verified! ${checkout.credits.toLocaleString()} credits added.`, "success");
            window.dispatchEvent(new Event("mohalla-usage-updated"));
        } catch (err) {
            setError(err instanceof Error ? err.message : "Payment verification failed.");
            setCheckout(null);
            await load();
        } finally {
            setBusy(false);
        }
    }

    async function cancelSub() {
        setBusy(true);
        setError("");
        try {
            const res = await api<{ dashboard: DashboardData }>("/billing/subscription/cancel", {
                method: "POST",
                body: "{}",
            });
            setData(res.dashboard);
            setNotice("Subscription will revert to Free at the end of your current period.");
            pushToast("Subscription scheduled to cancel at period end.", "info");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not cancel subscription.");
        } finally {
            setBusy(false);
        }
    }

    const allowance = data?.credits.monthly_allowance || 0;
    const monthlyRem = data?.credits.monthly_remaining || 0;
    const progressPct = allowance > 0 ? Math.min(100, Math.round((monthlyRem / allowance) * 100)) : 0;

    return (
        <>
            <Heading
                eyebrow="USAGE & BILLING"
                title="Unified orchestration credits and plans."
                description="Manage your subscription, track monthly vs. purchased credits, inspect model/chat/workflow consumption, and top up credits."
            />
            <Notice error={error} />
            {notice && <p className="demo-notice" role="status">{notice}</p>}

            {loading && !data ? (
                <div className="billing-grid">
                    <SkeletonLines lines={5} />
                    <SkeletonLines lines={5} />
                </div>
            ) : data ? (
                <>
                    <section className="billing-grid">
                        <article className="ws-card">
                            <div className="ws-between">
                                <span className="eyebrow">CURRENT SUBSCRIPTION</span>
                                <StatusIndicator value={data.subscription.cancel_at_period_end ? "cancelled" : data.subscription.status} />
                            </div>
                            <h2 className="billing-plan-name">{data.plan.name} Plan</h2>
                            <p>{data.plan.description}</p>
                            <dl className="ws-metadata billing-meta">
                                <div>
                                    <dt>Payment mode</dt>
                                    <dd>{data.runtime.payment_mode} ({data.subscription.gateway})</dd>
                                </div>
                                <div>
                                    <dt>Renewal / reset date</dt>
                                    <dd>{new Date(data.subscription.current_period_end).toLocaleDateString()}</dd>
                                </div>
                                <div>
                                    <dt>Max workflow nodes</dt>
                                    <dd>{String(data.plan.limits.max_workflow_nodes ?? 10)} nodes</dd>
                                </div>
                                <div>
                                    <dt>Concurrency limit</dt>
                                    <dd>{String(data.plan.limits.max_concurrency ?? 1)} active</dd>
                                </div>
                            </dl>
                            {data.plan.id !== "free" && !data.subscription.cancel_at_period_end && (
                                <div className="ws-actions">
                                    <button type="button" className="secondary-button" disabled={busy} onClick={() => void cancelSub()}>
                                        Cancel renewal
                                    </button>
                                </div>
                            )}
                        </article>

                        <article className="ws-card">
                            <div className="ws-between">
                                <span className="eyebrow">CREDIT WALLET</span>
                                <button className="secondary-button" type="button" onClick={() => void load()}>
                                    Refresh
                                </button>
                            </div>
                            <p className="billing-credits-hero">
                                <strong>{data.credits.total_remaining.toLocaleString()}</strong> available credits
                            </p>
                            <div className="billing-bar" role="progressbar" aria-valuenow={progressPct} aria-valuemin={0} aria-valuemax={100}>
                                <div className="billing-bar-fill" style={{ width: `${progressPct}%` }} />
                            </div>
                            <dl className="ws-metadata billing-meta">
                                <div>
                                    <dt>Monthly credits</dt>
                                    <dd>{data.credits.monthly_remaining.toLocaleString()} / {data.credits.monthly_allowance.toLocaleString()}</dd>
                                </div>
                                <div>
                                    <dt>Purchased credits</dt>
                                    <dd>{data.credits.purchased_remaining.toLocaleString()}</dd>
                                </div>
                                <div>
                                    <dt>Reserved (in-flight)</dt>
                                    <dd>{data.credits.reserved_credits.toLocaleString()}</dd>
                                </div>
                                <div>
                                    <dt>Total metered usage</dt>
                                    <dd>{data.usage.total_credits_used.toLocaleString()} credits</dd>
                                </div>
                            </dl>
                        </article>
                    </section>

                    {checkout && (
                        <section
                            className="ws-card billing-checkout-modal"
                            role="dialog"
                            aria-modal="true"
                            aria-label="Checkout confirmation"
                            tabIndex={-1}
                            onKeyDown={(e) => {
                                if (e.key === "Escape") {
                                    setCheckout(null);
                                }
                            }}
                        >
                            <div className="ws-between">
                                <div>
                                    <span className="eyebrow">
                                        {checkout.is_sandbox ? "SANDBOX CHECKOUT (NO REAL CHARGE)" : "RAZORPAY CHECKOUT"}
                                    </span>
                                    <h2>{checkout.item_name}</h2>
                                </div>
                                <button type="button" className="secondary-button" onClick={() => setCheckout(null)}>
                                    Close
                                </button>
                            </div>
                            <p className="ws-help">
                                Order <code>{checkout.order_id}</code> · Amount: <strong>{formatPrice(checkout.amount, checkout.currency)}</strong> · Credits: <strong>{checkout.credits.toLocaleString()}</strong>
                            </p>
                            {checkout.is_sandbox ? (
                                <div className="ws-actions">
                                    <button type="button" className="button" disabled={busy} onClick={() => void completeCheckout(false)}>
                                        <Icon name="check" />Verify &amp; Complete Sandbox Payment
                                    </button>
                                    <button type="button" className="secondary-button" disabled={busy} onClick={() => void completeCheckout(true)}>
                                        Simulate Payment Failure
                                    </button>
                                </div>
                            ) : (
                                <p className="ws-help">
                                    Live Razorpay checkout order created. Complete payment through Razorpay Checkout and submit server verification.
                                </p>
                            )}
                        </section>
                    )}

                    <section className="billing-plans-section">
                        <div className="ws-heading">
                            <span className="eyebrow">SUBSCRIPTION PLANS</span>
                            <h2>Scale your orchestration capacity</h2>
                            <p>Plans and pricing are backend-configured. Switch tiers seamlessly with unified credit allowances.</p>
                        </div>
                        <div className="billing-plans-grid">
                            {data.plans.map(plan => {
                                const isCurrent = data.plan.id === plan.id;
                                return (
                                    <article className={`ws-card billing-plan-card ${isCurrent ? "is-current" : ""}`} key={plan.id}>
                                            <div className="ws-between">
                                            <h3>{plan.name}</h3>
                                            {isCurrent && <Badge tone="success">Current</Badge>}
                                        </div>
                                        <p className="billing-plan-credits">
                                            {formatPrice(plan.price_inr_paise)} {plan.price_inr_paise > 0 ? "/ month" : ""}
                                        </p>
                                        <p className="ws-help">{plan.monthly_credits.toLocaleString()} monthly credits · {plan.description}</p>
                                        <ul className="billing-features">
                                            {plan.features.map(f => <li key={f}>{f}</li>)}
                                        </ul>
                                        <div className="ws-actions">
                                            <button
                                                type="button"
                                                className={isCurrent ? "secondary-button" : "button"}
                                                disabled={busy || (isCurrent && !data.subscription.cancel_at_period_end)}
                                                onClick={() => void startPlanCheckout(plan.id)}
                                            >
                                                {isCurrent ? "Active Plan" : plan.price_inr_paise === 0 ? "Switch to Free" : `Upgrade to ${plan.name}`}
                                            </button>
                                        </div>
                                    </article>
                                );
                            })}
                        </div>
                    </section>

                    <section className="billing-plans-section">
                        <div className="ws-heading">
                            <span className="eyebrow">TOP-UP CREDIT PACKS</span>
                            <h2>Additional credits when you need them</h2>
                            <p>Purchased credits remain separate from your monthly allowance and carry across billing cycles.</p>
                        </div>
                        <div className="billing-plans-grid">
                            {data.credit_packs.map(pack => (
                                <article className="ws-card billing-plan-card" key={pack.id}>
                                    <div className="ws-between">
                                        <h3>{pack.name}</h3>
                                        <span className="ws-status">{pack.credits.toLocaleString()} credits</span>
                                    </div>
                                    <p className="billing-plan-credits">{formatPrice(pack.price_inr_paise, pack.currency)}</p>
                                    <p className="ws-help">{pack.description}</p>
                                    <p className="ws-help">
                                        {pack.expiry_days ? `Valid for ${pack.expiry_days} days` : "No expiry"}
                                    </p>
                                    <div className="ws-actions">
                                        <button type="button" className="button" disabled={busy} onClick={() => void startPackCheckout(pack.id)}>
                                            <Icon name="billing" />Buy {pack.credits.toLocaleString()} credits
                                        </button>
                                    </div>
                                </article>
                            ))}
                        </div>
                    </section>

                    <section className="ws-card billing-analytics-card">
                        <div className="ws-between">
                            <div>
                                <span className="eyebrow">CONSUMPTION &amp; AUDIT</span>
                                <h2>Usage Analytics &amp; Ledger</h2>
                            </div>
                            <div className="chat-priority-pills" role="tablist">
                                <button type="button" role="tab" aria-selected={activeTab === "analytics"} aria-pressed={activeTab === "analytics"} onClick={() => setActiveTab("analytics")}>
                                    Analytics
                                </button>
                                <button type="button" role="tab" aria-selected={activeTab === "ledger"} aria-pressed={activeTab === "ledger"} onClick={() => setActiveTab("ledger")}>
                                    Credit Ledger ({data.transactions.length})
                                </button>
                                <button type="button" role="tab" aria-selected={activeTab === "payments"} aria-pressed={activeTab === "payments"} onClick={() => setActiveTab("payments")}>
                                    Payments ({data.payments.length})
                                </button>
                            </div>
                        </div>

                        {activeTab === "analytics" && (
                            <div className="billing-analytics-grid">
                                <div>
                                    <h3>By Model</h3>
                                    {data.analytics.by_model.length === 0 ? (
                                        <p className="ws-help">No model consumption recorded yet.</p>
                                    ) : (
                                        <table className="billing-table">
                                            <thead><tr><th>Model</th><th>Calls</th><th>Credits</th></tr></thead>
                                            <tbody>
                                                {data.analytics.by_model.map(m => (
                                                    <tr key={`${m.provider_key}-${m.model_id}`}>
                                                        <td>
                                                            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                                                                <ProviderLogo provider={m.provider_key} className="tpl-mini-logo" />
                                                                <div>
                                                                    <code>{m.model_id}</code>
                                                                    <br />
                                                                    <small>{m.provider_key}</small>
                                                                </div>
                                                            </div>
                                                        </td>
                                                        <td>{m.calls}</td>
                                                        <td>{m.credits}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    )}
                                </div>
                                <div>
                                    <h3>By Chat Session</h3>
                                    {data.analytics.by_chat.length === 0 ? (
                                        <p className="ws-help">No Chat Mode usage yet.</p>
                                    ) : (
                                        <table className="billing-table">
                                            <thead><tr><th>Conversation</th><th>Turns</th><th>Credits</th></tr></thead>
                                            <tbody>
                                                {data.analytics.by_chat.map(c => (
                                                    <tr key={c.session_id}>
                                                        <td><Link href={`/app?session=${c.session_id}`}>{c.title}</Link></td>
                                                        <td>{c.turns}</td>
                                                        <td>{c.credits}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    )}
                                </div>
                                <div>
                                    <h3>By Workflow</h3>
                                    {data.analytics.by_workflow.length === 0 ? (
                                        <p className="ws-help">No Developer Mode workflow runs yet.</p>
                                    ) : (
                                        <table className="billing-table">
                                            <thead><tr><th>Workflow</th><th>Runs</th><th>Credits</th></tr></thead>
                                            <tbody>
                                                {data.analytics.by_workflow.map(w => (
                                                    <tr key={w.workflow_id}>
                                                        <td><Link href={`/app/workflows?id=${w.workflow_id}`}>{w.name}</Link></td>
                                                        <td>{w.executions}</td>
                                                        <td>{w.credits}</td>
                                                    </tr>
                                                ))}
                                            </tbody>
                                        </table>
                                    )}
                                </div>
                            </div>
                        )}

                        {activeTab === "ledger" && (
                            <div className="billing-table-wrap" role="region" aria-label="Credit ledger" tabIndex={0}>
                                <table className="billing-table">
                                    <thead>
                                        <tr><th>Type</th><th>Amount</th><th>Balance</th><th>Description</th><th>Time</th></tr>
                                    </thead>
                                    <tbody>
                                        {data.transactions.map(tx => (
                                            <tr key={tx.id}>
                                                <td><span className="ws-status">{tx.tx_type}</span></td>
                                                <td>{tx.amount > 0 ? `+${tx.amount}` : tx.amount}</td>
                                                <td>{tx.balance_after.toLocaleString()}</td>
                                                <td>{tx.description}</td>
                                                <td>{new Date(tx.created_at).toLocaleString()}</td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}

                        {activeTab === "payments" && (
                            data.payments.length === 0 ? (
                                <p className="ws-help">No payment transactions recorded yet.</p>
                            ) : (
                                <div className="billing-table-wrap" role="region" aria-label="Payment transactions" tabIndex={0}>
                                    <table className="billing-table">
                                        <thead>
                                            <tr><th>Purpose</th><th>Gateway</th><th>Order ID</th><th>Amount</th><th>Status</th><th>Time</th></tr>
                                        </thead>
                                        <tbody>
                                            {data.payments.map(p => (
                                                <tr key={p.id}>
                                                    <td>{p.purpose} ({p.reference_id})</td>
                                                    <td>{p.gateway}</td>
                                                    <td><code>{p.gateway_order_id || "—"}</code></td>
                                                    <td>{formatPrice(p.amount, p.currency)}</td>
                                                    <td><StatusIndicator value={p.status === "verified" ? "succeeded" : p.status} /></td>
                                                    <td>{new Date(p.created_at).toLocaleString()}</td>
                                                </tr>
                                            ))}
                                        </tbody>
                                    </table>
                                </div>
                            )
                        )}
                    </section>
                </>
            ) : null}
        </>
    );
}
