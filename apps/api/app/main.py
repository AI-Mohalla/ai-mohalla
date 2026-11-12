from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import settings
from app.observability.middleware import RequestIdMiddleware
from app.persistence import database as persistence
from app.providers.factory import get_adapter
from app.registry.catalog import capabilities_from_rows, seed_capabilities


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_runtime()
    if settings.app_env == "development":
        persistence.Base.metadata.create_all(bind=persistence.engine)
    db = persistence.SessionLocal()
    try:
        if settings.app_env == "development":
            seed_capabilities(db)
        else:
            available = [item for item in capabilities_from_rows(db) if item.available]
            if not available:
                raise RuntimeError("Production requires an explicitly provisioned, available capability catalog.")
            for capability in available:
                if not capability.model_id.strip():
                    raise RuntimeError("Available production capabilities require a model identifier.")
                get_adapter(capability.provider_key)
    finally:
        db.close()
    yield


app = FastAPI(title="AI Mohalla API", version="0.1.0", lifespan=lifespan)
app.add_middleware(RequestIdMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)
