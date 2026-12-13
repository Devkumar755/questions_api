"""API v1 router aggregating all v1 endpoint modules."""

from fastapi import APIRouter

from app.api.v1.endpoints import items,questions

api_router = APIRouter()
api_router.include_router(items.router, prefix="/items", tags=["items"])
api_router.include_router(questions.router, prefix="/questions", tags=["questions"])