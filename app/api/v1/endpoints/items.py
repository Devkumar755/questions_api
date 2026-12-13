"""Thin HTTP routes for Item CRUD operations."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_db
from app.schemas.item import ItemCreate, ItemRead, ItemUpdate
from app.services.item_service import (
    ItemNotFoundError,
    ItemService,
    ItemValidationError,
)

router = APIRouter()


@contextmanager
def _map_domain_errors() -> Iterator[None]:
    """Translate service-layer domain errors into HTTP exceptions."""
    try:
        yield
    except ItemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ItemValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=ItemRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create an item",
)
async def create_item(
    payload: ItemCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ItemRead:
    """Create a new item."""
    service = ItemService(db)
    with _map_domain_errors():
        item = await service.create_item(payload)
        return ItemRead.model_validate(item)


@router.get(
    "",
    response_model=List[ItemRead],
    status_code=status.HTTP_200_OK,
    summary="List items",
)
async def list_items(
    skip: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(
        default=100,
        ge=1,
        le=500,
        description="Maximum number of records to return",
    ),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> List[ItemRead]:
    """Return a paginated list of items."""
    service = ItemService(db)
    with _map_domain_errors():
        items = await service.list_items(skip=skip, limit=limit)
        return [ItemRead.model_validate(item) for item in items]


@router.get(
    "/{item_id}",
    response_model=ItemRead,
    status_code=status.HTTP_200_OK,
    summary="Get an item by ID",
)
async def get_item(
    item_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ItemRead:
    """Retrieve a single item by its MongoDB ObjectId."""
    service = ItemService(db)
    with _map_domain_errors():
        item = await service.get_item(item_id)
        return ItemRead.model_validate(item)


@router.patch(
    "/{item_id}",
    response_model=ItemRead,
    status_code=status.HTTP_200_OK,
    summary="Update an item",
)
async def update_item(
    item_id: str,
    payload: ItemUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> ItemRead:
    """Partially update an existing item."""
    service = ItemService(db)
    with _map_domain_errors():
        item = await service.update_item(item_id, payload)
        return ItemRead.model_validate(item)


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an item",
)
async def delete_item(
    item_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> Response:
    """Delete an item by its MongoDB ObjectId."""
    service = ItemService(db)
    with _map_domain_errors():
        await service.delete_item(item_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
