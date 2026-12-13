"""Thin HTTP routes for Question operations."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_db
from app.schemas.question import (
    QuestionCreate,
    QuestionListResponse,
    QuestionRead,
    QuestionUpdate,
)
from app.services.question_service import (
    QuestionNotFoundError,
    QuestionService,
    QuestionValidationError,
)

router = APIRouter()


@contextmanager
def _map_domain_errors() -> Iterator[None]:
    """Translate service-layer domain errors into HTTP exceptions."""
    try:
        yield
    except QuestionNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except QuestionValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=QuestionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a question",
)
async def create_question(
    payload: QuestionCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> QuestionRead:
    """Insert a new question into the questions collection."""
    service = QuestionService(db)
    with _map_domain_errors():
        question = await service.create_question(payload)
        return QuestionRead.model_validate(question)


@router.get(
    "",
    response_model=QuestionListResponse,
    status_code=status.HTTP_200_OK,
    summary="List questions with pagination",
)
async def list_questions(
    skip: int = Query(default=0, ge=0, description="Number of questions to skip"),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of questions to return",
    ),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> QuestionListResponse:
    """Return a paginated list of questions and total count."""
    service = QuestionService(db)
    with _map_domain_errors():
        questions, total = await service.list_questions(skip=skip, limit=limit)
        return QuestionListResponse(
            items=[QuestionRead.model_validate(q) for q in questions],
            total=total,
            skip=skip,
            limit=limit,
        )


@router.get(
    "/{question_id}",
    response_model=QuestionRead,
    status_code=status.HTTP_200_OK,
    summary="Get a question by ID",
)
async def get_question(
    question_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> QuestionRead:
    """Retrieve a single question by its MongoDB ObjectId."""
    service = QuestionService(db)
    with _map_domain_errors():
        question = await service.get_question(question_id)
        return QuestionRead.model_validate(question)


@router.patch(
    "/{question_id}",
    response_model=QuestionRead,
    status_code=status.HTTP_200_OK,
    summary="Update a question",
)
async def update_question(
    question_id: str,
    payload: QuestionUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> QuestionRead:
    """Partially update an existing question."""
    service = QuestionService(db)
    with _map_domain_errors():
        question = await service.update_question(question_id, payload)
        return QuestionRead.model_validate(question)


@router.delete(
    "/{question_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a question",
)
async def delete_question(
    question_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    """Delete a question by its MongoDB ObjectId."""
    service = QuestionService(db)
    with _map_domain_errors():
        await service.delete_question(question_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
