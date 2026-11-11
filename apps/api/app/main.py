from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.config import settings
from app.observability.middleware import RequestIdMiddleware
from app.persistence import database as persistence
from app.registry.catalog import seed_capabilities


@asynccontextmanager
async def lifespan(_: FastAPI):
    persistence.Base.metadata.create_all(bind=persistence.engine)
    db = persistence.SessionLocal()
    try:
        seed_capabilities(db)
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
