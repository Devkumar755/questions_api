"""Quiz game endpoints. All routes require a logged-in user."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.user import UserDocument
from app.schemas.game import (
    AnswerRequest,
    AnswerResult,
    CategoryRead,
    GameHistoryResponse,
    GameSessionRead,
    GameStartRequest,
    LeaderboardEntry,
    PlayerStats,
)
from app.services.game_service import (
    GameConflictError,
    GameNotFoundError,
    GameService,
    GameValidationError,
)

router = APIRouter()


@contextmanager
def _map_domain_errors() -> Iterator[None]:
    try:
        yield
    except GameNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except GameValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    except GameConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get("/categories", response_model=List[CategoryRead], summary="List question categories")
async def list_categories(db: AsyncIOMotorDatabase = Depends(get_db)) -> List[CategoryRead]:
    return await GameService(db).list_categories()


@router.post(
    "/start",
    response_model=GameSessionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Start a new game with random questions",
)
async def start_game(
    payload: GameStartRequest,
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GameSessionRead:
    service = GameService(db)
    with _map_domain_errors():
        session = await service.start_game(current_user.id, payload)
    return service.to_session_read(session)


@router.get(
    "/history",
    response_model=GameHistoryResponse,
    summary="List my games (newest first)",
)
async def history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GameHistoryResponse:
    service = GameService(db)
    items, total = await service.history(current_user.id, skip=skip, limit=limit)
    return GameHistoryResponse(
        items=[service.to_summary(s) for s in items], total=total, skip=skip, limit=limit
    )


@router.get(
    "/leaderboard",
    response_model=List[LeaderboardEntry],
    summary="Top players by total score",
)
async def leaderboard(
    limit: int = Query(default=10, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[LeaderboardEntry]:
    return await GameService(db).leaderboard(limit=limit)


@router.get("/stats/me", response_model=PlayerStats, summary="My overall stats")
async def my_stats(
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> PlayerStats:
    return await GameService(db).stats(current_user.id)


@router.get("/{game_id}", response_model=GameSessionRead, summary="Get one of my games")
async def get_game(
    game_id: str,
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GameSessionRead:
    service = GameService(db)
    with _map_domain_errors():
        session = await service.get_game(current_user.id, game_id)
    return service.to_session_read(session)


@router.post(
    "/{game_id}/answer",
    response_model=AnswerResult,
    status_code=status.HTTP_200_OK,
    summary="Answer a question in a game",
)
async def answer_question(
    game_id: str,
    payload: AnswerRequest,
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> AnswerResult:
    with _map_domain_errors():
        return await GameService(db).answer(current_user.id, game_id, payload)


@router.post(
    "/{game_id}/finish",
    response_model=GameSessionRead,
    status_code=status.HTTP_200_OK,
    summary="Finish a game early (unanswered = wrong)",
)
async def finish_game(
    game_id: str,
    current_user: UserDocument = Depends(get_current_user),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> GameSessionRead:
    service = GameService(db)
    with _map_domain_errors():
        session = await service.finish(current_user.id, game_id)
    return service.to_session_read(session)
