"""FastAPI application entrypoint, lifespan management, middleware, and health check."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging
from typing import Dict

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import close_mongo_connection, ensure_indexes, get_database
from app.core.middleware import (
    StandardResponseMiddleware,
    register_exception_handlers,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown resources."""
    try:
        await ensure_indexes(get_database())
    except Exception:  # pragma: no cover - don't block startup if Mongo is unreachable
        logging.getLogger(__name__).exception("Could not create MongoDB indexes")
    yield
    await close_mongo_connection()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    debug=settings.DEBUG,
    lifespan=lifespan,
)

register_exception_handlers(app)
app.add_middleware(StandardResponseMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(
    "/health",
    status_code=status.HTTP_200_OK,
    tags=["health"],
    summary="Health check",
)
async def health_check() -> Dict[str, str]:
    """Return service liveness status."""
    return {"status": "ok"}


app.include_router(api_router, prefix=settings.API_V1_PREFIX)
