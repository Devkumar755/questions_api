"""Async MongoDB (Motor) repository for Item persistence."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, ReturnDocument

from app.models.item import ITEMS_COLLECTION, ItemDocument


class ItemRepository:
    """Encapsulates async Motor queries for the items collection."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[ITEMS_COLLECTION]

    async def create(
        self,
        *,
        name: str,
        description: Optional[str] = None,
    ) -> ItemDocument:
        """Insert a new item document and return its domain representation."""
        created_at = datetime.now(timezone.utc)
        document: Dict[str, Any] = {
            "name": name,
            "description": description,
            "created_at": created_at,
        }
        result = await self.collection.insert_one(document)
        return ItemDocument(
            id=str(result.inserted_id),
            name=name,
            description=description,
            created_at=created_at,
        )

    async def get_by_id(self, item_id: str) -> Optional[ItemDocument]:
        """Fetch an item by ObjectId string, returning None if invalid or missing."""
        if not ObjectId.is_valid(item_id):
            return None

        document = await self.collection.find_one({"_id": ObjectId(item_id)})
        if document is None:
            return None
        return ItemDocument.from_mongo(document)

    async def list_items(self, *, skip: int = 0, limit: int = 100) -> List[ItemDocument]:
        """Return a paginated list of items ordered by creation order (_id)."""
        cursor = (
            self.collection.find()
            .sort("_id", ASCENDING)
            .skip(skip)
            .limit(limit)
        )
        documents = await cursor.to_list(length=limit)
        return [ItemDocument.from_mongo(doc) for doc in documents]

    async def update(
        self,
        item_id: str,
        updates: Dict[str, Any],
    ) -> Optional[ItemDocument]:
        """Apply partial field updates to an item and return the updated document."""
        if not ObjectId.is_valid(item_id):
            return None

        document = await self.collection.find_one_and_update(
            {"_id": ObjectId(item_id)},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            return None
        return ItemDocument.from_mongo(document)

    async def delete(self, item_id: str) -> bool:
        """Delete an item by ObjectId string, returning whether a document was removed."""
        if not ObjectId.is_valid(item_id):
            return False

        result = await self.collection.delete_one({"_id": ObjectId(item_id)})
        return result.deleted_count > 0
