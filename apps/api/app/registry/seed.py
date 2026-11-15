"""Explicit operator command: python -m app.registry.seed (empty catalog only)."""
import argparse
from app.persistence.models import CapabilityRow
from app.config import settings
from app.persistence.database import SessionLocal
from app.registry.catalog import seed_capabilities


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--add-anthropic", action="store_true", help="Add one configured Anthropic capability without changing existing entries")
    args = parser.parse_args()
    settings.validate_runtime()
    with SessionLocal() as session:
        seed_capabilities(session)
        if args.add_anthropic:
            if not settings.anthropic_model.strip():
                raise SystemExit("Set ANTHROPIC_MODEL explicitly before provisioning.")
            if not session.get(CapabilityRow, "anthropic-general"):
                session.add(CapabilityRow(id="anthropic-general", name="Anthropic General",
                    purpose="General text capability through Anthropic Messages", supported_tasks=["explain", "summarize", "code", "other"],
                    cost_tier=2, latency_tier=2, quality_tier=2, provider_key="anthropic", model_id=settings.anthropic_model,
                    available=True, is_default=False))
                session.commit()
    print("Catalog seed checked. Existing entries were not overwritten.")


if __name__ == "__main__":
    main()
