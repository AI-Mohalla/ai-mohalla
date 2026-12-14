"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, Heading, Notice } from "../client";
import { Icon } from "../../components/ui-icon";
import { Badge, ProviderLogo, SkeletonLines, useToast, providerLabel } from "../../components/ui";

export type TemplateSummary = {
    id: string;
    slug: string;
    name: string;
    description: string;
    category: string;
    use_case: string;
    complexity: string;
    version: number;
    visibility: string;
    expected_output: string;
    node_count: number;
    recommended_models: { node_name: string; role: string; model_id: string; provider_key: string }[];
    validation: { estimated_credits: number; estimated_min_credits: number; estimated_max_credits: number };
};

export default function TemplatesPage() {
    const router = useRouter();
    const { pushToast } = useToast();
    const [templates, setTemplates] = useState<TemplateSummary[]>([]);
    const [category, setCategory] = useState("All");
    const [loading, setLoading] = useState(true);
    const [busySlug, setBusySlug] = useState("");
    const [error, setError] = useState("");

    useEffect(() => {
        api<TemplateSummary[]>("/workflows/templates")
            .then(setTemplates)
            .catch(err => setError(err instanceof Error ? err.message : "Could not load templates."))
            .finally(() => setLoading(false));
    }, []);

    async function importTemplate(slug: string, name: string) {
        setBusySlug(slug);
        setError("");
        try {
            const wf = await api<{ id: string }>(`/workflows/templates/${slug}/import`, {
                method: "POST",
                body: "{}",
            });
            pushToast(`Imported "${name}" into Developer Mode.`, "success");
            router.push(`/app/workflows?id=${wf.id}`);
        } catch (err) {
            setError(err instanceof Error ? err.message : "Could not import template.");
            setBusySlug("");
        }
    }

    const categories = ["All", ...Array.from(new Set(templates.map(t => t.category)))];
    const visible = category === "All" ? templates : templates.filter(t => t.category === category);

    return (
        <>
            <Heading
                eyebrow="WORKFLOW TEMPLATES"
                title="Ready-to-run multi-agent pipelines."
                description="Inspect visual node graphs, review recommended models and credit estimates, and import any pipeline into Developer Mode to customize and execute."
            />
            <Notice error={error} />

            <div className="ws-actions">
                <Link className="secondary-button" href="/app/workflows">
                    <Icon name="workflow" />Blank Developer Canvas
                </Link>
                <div className="chat-priority-pills" role="group" aria-label="Filter templates by category">
                    {categories.map(cat => (
                        <button
                            key={cat}
                            type="button"
                            aria-pressed={category === cat}
                            onClick={() => setCategory(cat)}
                        >
                            {cat}
                        </button>
                    ))}
                </div>
            </div>

            {loading ? (
                <div className="tpl-grid">
                    <SkeletonLines lines={4} />
                    <SkeletonLines lines={4} />
                    <SkeletonLines lines={4} />
                </div>
            ) : (
                <div className="tpl-grid">
                    {visible.map(tpl => (
                        <article className="ws-card tpl-card" key={tpl.id}>
                            <div className="ws-between">
                                <Badge tone="neutral">
                                    {tpl.category} · {tpl.complexity}
                                </Badge>
                                <Badge tone="brand">
                                    {tpl.visibility === "private" ? "Saved" : `~${tpl.validation.estimated_credits} cr`}
                                </Badge>
                            </div>
                            <h2>{tpl.name}</h2>
                            <p>{tpl.description}</p>
                            <p className="ws-help" style={{ margin: "2px 0" }}>
                                <strong>Use case:</strong> {tpl.use_case}
                            </p>

                            <div className="tpl-steps" aria-label="Recommended agents and models">
                                {tpl.recommended_models.map(m => (
                                    <span
                                        key={`${tpl.slug}-${m.node_name}`}
                                        className="tpl-step"
                                        style={{ display: "inline-flex", alignItems: "center", gap: 6 }}
                                    >
                                        <ProviderLogo provider={m.provider_key} className="tpl-mini-logo" />
                                        <span>
                                            {m.role}: {providerLabel(m.provider_key)} ({m.model_id})
                                        </span>
                                    </span>
                                ))}
                            </div>

                            <div className="ws-actions tpl-actions">
                                <Link className="secondary-button" href={`/app/templates/${tpl.slug}`}>
                                    <Icon name="eye" />Preview graph
                                </Link>
                                <button
                                    type="button"
                                    className="button small"
                                    disabled={busySlug === tpl.slug}
                                    onClick={() => void importTemplate(tpl.slug, tpl.name)}
                                >
                                    <Icon name="workflow" />
                                    {busySlug === tpl.slug ? "Importing…" : "Import & Edit"}
                                </button>
                            </div>
                        </article>
                    ))}
                </div>
            )}
        </>
    );
}
