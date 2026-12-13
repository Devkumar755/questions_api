"""API v1 router aggregating all v1 endpoint modules."""

from fastapi import APIRouter, Depends

from app.api.v1.endpoints import auth, game, questions
from app.core.auth import get_current_user

# Every route except /auth/signup and /auth/login requires a valid Bearer token.
protected = [Depends(get_current_user)]

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(
    questions.router, prefix="/questions", tags=["questions"], dependencies=protected
)
api_router.include_router(game.router, prefix="/game", tags=["game"], dependencies=protected)
