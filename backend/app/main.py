"""SVANI — FastAPI Application Entry Point"""
from contextlib import asynccontextmanager
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.config import settings
from app.core.database import init_db
from app.core.redis_client import init_redis
from app.core.logging import setup_logging
from app.api.routes import calls, grievances, analytics, health, websocket_gateway
from app.services.learning_store import learning_store
from app.services.audit_trail import audit_trail

setup_logging()
logger = structlog.get_logger()

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("SVANI Engine starting...")
    await init_db()
    await init_redis()
    await learning_store.init()
    await audit_trail.init()
    logger.info("SVANI Engine ready — Verification Loop active.")
    yield
    logger.info("SVANI Engine shutting down.")

app = FastAPI(
    title="SVANI — Sovereign Voice Assistant for National Interactions",
    description=(
        "Karnataka 1092 Helpline AI — "
        "Verified Voice-to-Voice Understanding with 3-State Confirmation Loop"
    ),
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS_LIST,
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1000)

app.include_router(health.router,      prefix="/health",            tags=["Health"])
app.include_router(calls.router,       prefix="/api/v1/calls",      tags=["Calls"])
app.include_router(grievances.router,  prefix="/api/v1/grievances", tags=["Grievances"])
app.include_router(analytics.router,   prefix="/api/v1/analytics",  tags=["Analytics"])
app.include_router(websocket_gateway.router, prefix="/ws",          tags=["WebSocket"])
