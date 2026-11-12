"""Explicit operator command: python -m app.registry.seed (empty catalog only)."""
from app.config import settings
from app.persistence.database import SessionLocal
from app.registry.catalog import seed_capabilities


def main() -> None:
    settings.validate_runtime()
    with SessionLocal() as session:
        seed_capabilities(session)
    print("Catalog seed checked. Existing entries were not overwritten.")


if __name__ == "__main__":
    main()
