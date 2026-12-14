from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import SQLAlchemyError

from app.api.router import api_router
from app.billing.plans import seed_plans
from app.config import settings
from app.observability.middleware import RequestIdMiddleware
from app.persistence import database as persistence
from app.providers.factory import get_adapter
from app.registry.catalog import capabilities_from_rows, seed_capabilities
from app.registry.models_catalog import seed_model_registry
from app.workflows.templates import seed_workflow_templates


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_runtime()
    from app.domain.catalog import load_facts
    load_facts(settings.catalog_facts_path)
    if settings.app_env == "development":
        persistence.Base.metadata.create_all(bind=persistence.engine)
    db = persistence.SessionLocal()
    try:
        if settings.app_env == "development":
            seed_capabilities(db)
            seed_model_registry(db)
            seed_plans(db)
            seed_workflow_templates(db)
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


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic's default API errors include submitted values, including passwords.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]})


@app.middleware("http")
async def private_response_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith(("/v1/runs", "/v1/labs", "/v1/routing", "/v1/usage", "/v1/runtime", "/v1/chat", "/v1/models", "/v1/workflows", "/v1/workflow-executions", "/v1/billing", "/v1/history", "/v1/providers")):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(SQLAlchemyError)
async def persistence_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse(status_code=503, content={"detail": "Saved records are temporarily unavailable. Check history before resubmitting."}, headers={"Cache-Control": "no-store"})
