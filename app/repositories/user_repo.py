"""Async MongoDB (Motor) repository for User persistence."""

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.user import USERS_COLLECTION, UserDocument


class UserRepository:
    """Encapsulates async Motor queries for the users collection."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[USERS_COLLECTION]

    async def create(self, *, email: str, number: str, password_hash: str) -> UserDocument:
        """Insert a new user document."""
        created_at = datetime.now(timezone.utc)
        document: Dict[str, Any] = {
            "email": email,
            "number": number,
            "password_hash": password_hash,
            "created_at": created_at,
        }
        result = await self.collection.insert_one(document)
        return UserDocument(
            id=str(result.inserted_id),
            email=email,
            number=number,
            password_hash=password_hash,
            created_at=created_at,
        )

    async def get_by_id(self, user_id: str) -> Optional[UserDocument]:
        """Fetch a user by ObjectId string."""
        if not ObjectId.is_valid(user_id):
            return None
        document = await self.collection.find_one({"_id": ObjectId(user_id)})
        return UserDocument.from_mongo(document) if document else None

    async def get_by_email(self, email: str) -> Optional[UserDocument]:
        """Fetch a user by (lower-cased) email."""
        document = await self.collection.find_one({"email": email})
        return UserDocument.from_mongo(document) if document else None

    async def get_by_number(self, number: str) -> Optional[UserDocument]:
        """Fetch a user by phone number."""
        document = await self.collection.find_one({"number": number})
        return UserDocument.from_mongo(document) if document else None
