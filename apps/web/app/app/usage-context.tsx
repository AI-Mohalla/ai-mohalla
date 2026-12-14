"use client";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

export type UsageSummary = {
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
        current_period_start: string;
        current_period_end: string;
    };
    credits: {
        monthly_remaining: number;
        purchased_remaining: number;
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
    recent_usage: {
        id: string;
        source_type: string;
        source_id: string;
        provider_key: string;
        model_id: string;
        input_tokens: number | null;
        output_tokens: number | null;
        credits_charged: number;
        is_finalized: boolean;
        created_at: string;
    }[];
    runtime: {
        provider_mode: string;
        payment_mode: string;
    };
};

type UsageContextValue = {
    summary: UsageSummary | null;
    loading: boolean;
    error: string;
    refresh: () => Promise<void>;
};

const UsageContext = createContext<UsageContextValue>({
    summary: null,
    loading: true,
    error: "",
    refresh: async () => {},
});

export function UsageProvider({ children }: { children: React.ReactNode }) {
    const [summary, setSummary] = useState<UsageSummary | null>(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const refresh = useCallback(async () => {
        try {
            const response = await fetch("/backend/v1/usage/summary", { cache: "no-store" });
            if (response.status === 401) {
                window.dispatchEvent(new Event("mohalla-session-expired"));
                return;
            }
            if (!response.ok) throw new Error("Unable to load usage summary.");
            const data = (await response.json()) as UsageSummary;
            setSummary(data);
            setError("");
        } catch (err) {
            setError(err instanceof Error ? err.message : "Unable to load usage summary.");
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        void refresh();
        const handler = () => {
            void refresh();
        };
        window.addEventListener("mohalla-usage-updated", handler);
        return () => window.removeEventListener("mohalla-usage-updated", handler);
    }, [refresh]);

    return (
        <UsageContext.Provider value={{ summary, loading, error, refresh }}>
            {children}
        </UsageContext.Provider>
    );
}

export function useUsage() {
    return useContext(UsageContext);
}
