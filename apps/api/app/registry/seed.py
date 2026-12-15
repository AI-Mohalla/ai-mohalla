"""Explicit operator command: python -m app.registry.seed [--add-anthropic] [--add-groq] [--all]."""
import argparse
from app.billing.plans import seed_plans
from app.persistence.models import CapabilityRow
from app.config import settings
from app.persistence import database
from app.registry.catalog import seed_capabilities
from app.registry.models_catalog import groq_model_specs, seed_model_registry
from app.workflows.templates import seed_workflow_templates


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--add-anthropic", action="store_true", help="Add one configured Anthropic capability without changing existing entries")
    parser.add_argument("--add-groq", action="store_true", help="Add Groq capabilities for single runs and Labs")
    parser.add_argument("--all", action="store_true", help="Seed capabilities, model registry, subscription plans, credit packs, and workflow templates")
    args = parser.parse_args()
    settings.validate_runtime()
    live_groq_seed = args.add_groq and settings.provider_mode == "live"
    if live_groq_seed and not settings.groq_api_key.strip():
        raise SystemExit("Set GROQ_API_KEY before provisioning live Groq capabilities.")
    with database.SessionLocal() as session:
        if not live_groq_seed or settings.openai_api_key.strip():
            seed_capabilities(session)
        if args.all:
            seed_model_registry(session)
            seed_plans(session)
            seed_workflow_templates(session)
        if args.add_anthropic:
            if not settings.anthropic_model.strip():
                raise SystemExit("Set ANTHROPIC_MODEL explicitly before provisioning.")
            if not session.get(CapabilityRow, "anthropic-general"):
                session.add(CapabilityRow(id="anthropic-general", name="Anthropic General",
                    purpose="General text capability through Anthropic Messages", supported_tasks=["explain", "summarize", "code", "other"],
                    cost_tier=2, latency_tier=2, quality_tier=2, provider_key="anthropic", model_id=settings.anthropic_model,
                    available=True, is_default=False))
                session.commit()
        if args.add_groq:
            for spec in groq_model_specs():
                if session.get(CapabilityRow, spec.id) is None:
                    session.add(CapabilityRow(
                        id=spec.id,
                        name=spec.name,
                        purpose=spec.description,
                        supported_tasks=spec.supported_tasks,
                        cost_tier=spec.cost_tier,
                        latency_tier=spec.latency_tier,
                        quality_tier=spec.quality_tier,
                        provider_key=spec.provider_key,
                        model_id=spec.model_id,
                        available=True,
                        is_default=False,
                    ))
            session.commit()
    print("Catalog seed checked. Existing entries were not overwritten.")


if __name__ == "__main__":
    main()
