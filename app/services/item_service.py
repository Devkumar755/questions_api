"""Business logic and domain validation for Items."""

from typing import List

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.item import ItemDocument
from app.repositories.item_repo import ItemRepository
from app.schemas.item import ItemCreate, ItemUpdate


class DomainError(Exception):
    """Base class for service-layer domain errors."""


class ItemNotFoundError(DomainError):
    """Raised when an item with the requested ID does not exist."""

    def __init__(self, item_id: str) -> None:
        super().__init__(f"Item with id {item_id} was not found.")
        self.item_id = item_id


class ItemValidationError(DomainError):
    """Raised when domain-level validation fails."""


class ItemService:
    """Coordinates Item domain rules and repository operations."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.repo = ItemRepository(db)

    @staticmethod
    def _validate_object_id(item_id: str) -> None:
        if not ObjectId.is_valid(item_id):
            raise ItemValidationError(f"Invalid item id '{item_id}'.")

    async def create_item(self, payload: ItemCreate) -> ItemDocument:
        """Validate input and persist a new Item document."""
        normalized_name = payload.name.strip()
        if not normalized_name:
            raise ItemValidationError("Item name cannot be blank.")

        normalized_description = (
            payload.description.strip()
            if payload.description is not None
            else None
        )

        return await self.repo.create(
            name=normalized_name,
            description=normalized_description,
        )

    async def get_item(self, item_id: str) -> ItemDocument:
        """Retrieve an Item by ObjectId string or raise ItemNotFoundError."""
        self._validate_object_id(item_id)

        item = await self.repo.get_by_id(item_id)
        if item is None:
            raise ItemNotFoundError(item_id)
        return item

    async def list_items(self, *, skip: int = 0, limit: int = 100) -> List[ItemDocument]:
        """List items with validated pagination bounds."""
        if skip < 0:
            raise ItemValidationError("skip must be greater than or equal to 0.")
        if limit < 1 or limit > 500:
            raise ItemValidationError("limit must be between 1 and 500.")

        return await self.repo.list_items(skip=skip, limit=limit)

    async def update_item(self, item_id: str, payload: ItemUpdate) -> ItemDocument:
        """Validate partial updates and persist them to MongoDB."""
        self._validate_object_id(item_id)

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            raise ItemValidationError("At least one field must be provided for update.")

        if "name" in updates:
            raw_name = updates["name"]
            if raw_name is None or not raw_name.strip():
                raise ItemValidationError("Item name cannot be blank or null.")
            updates["name"] = raw_name.strip()

        if "description" in updates and updates["description"] is not None:
            updates["description"] = updates["description"].strip()

        updated_item = await self.repo.update(item_id, updates)
        if updated_item is None:
            raise ItemNotFoundError(item_id)
        return updated_item

    async def delete_item(self, item_id: str) -> None:
        """Delete an Item by ObjectId string or raise ItemNotFoundError."""
        self._validate_object_id(item_id)

        deleted = await self.repo.delete(item_id)
        if not deleted:
            raise ItemNotFoundError(item_id)
