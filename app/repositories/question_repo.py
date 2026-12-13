"""Async MongoDB (Motor) repository for Question persistence."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import ASCENDING, ReturnDocument

from app.models.question import QUESTIONS_COLLECTION, QuestionDocument


class QuestionRepository:
    """Encapsulates async Motor queries for the questions collection."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[QUESTIONS_COLLECTION]

    async def create(
        self,
        *,
        question: str,
        options: List[str],
        answer: str,
        category: Optional[str] = None,
    ) -> QuestionDocument:
        """Insert a new question document into the questions collection."""
        created_at = datetime.now(timezone.utc)
        document: Dict[str, Any] = {
            "question": question,
            "options": options,
            "answer": answer,
            "category": category,
            "created_at": created_at,
        }
        result = await self.collection.insert_one(document)
        return QuestionDocument(
            id=str(result.inserted_id),
            question=question,
            options=options,
            answer=answer,
            category=category,
            created_at=created_at,
        )

    async def get_by_id(self, question_id: str) -> Optional[QuestionDocument]:
        """Fetch a question by ObjectId string, returning None if invalid or missing."""
        if not ObjectId.is_valid(question_id):
            return None

        document = await self.collection.find_one({"_id": ObjectId(question_id)})
        if document is None:
            return None
        return QuestionDocument.from_mongo(document)

    async def list_questions(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> List[QuestionDocument]:
        """Return a paginated list of questions ordered by creation (_id)."""
        cursor = (
            self.collection.find()
            .sort("_id", ASCENDING)
            .skip(skip)
            .limit(limit)
        )
        documents = await cursor.to_list(length=limit)
        return [QuestionDocument.from_mongo(doc) for doc in documents]

    async def count_questions(self) -> int:
        """Return the total number of question documents."""
        return await self.collection.count_documents({})

    async def update(
        self,
        question_id: str,
        updates: Dict[str, Any],
    ) -> Optional[QuestionDocument]:
        """Apply partial field updates to a question and return the updated document."""
        if not ObjectId.is_valid(question_id):
            return None

        document = await self.collection.find_one_and_update(
            {"_id": ObjectId(question_id)},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            return None
        return QuestionDocument.from_mongo(document)

    async def delete(self, question_id: str) -> bool:
        """Delete a question by ObjectId string, returning whether one was removed."""
        if not ObjectId.is_valid(question_id):
            return False

        result = await self.collection.delete_one({"_id": ObjectId(question_id)})
        return result.deleted_count > 0


    async def get_by_id(self, question_id: str) -> Optional[QuestionDocument]:
        """Fetch a question by ObjectId string, returning None if invalid or missing."""
        if not ObjectId.is_valid(question_id):
            return None

        document = await self.collection.find_one({"_id": ObjectId(question_id)})
        if document is None:
            return None
        return QuestionDocument.from_mongo(document)

    async def list_questions(
        self,
        *,
        skip: int = 0,
        limit: int = 20,
    ) -> List[QuestionDocument]:
        """Return a paginated list of questions ordered by creation (_id)."""
        cursor = (
            self.collection.find()
            .sort("_id", ASCENDING)
            .skip(skip)
            .limit(limit)
        )
        documents = await cursor.to_list(length=limit)
        return [QuestionDocument.from_mongo(doc) for doc in documents]

    async def count_questions(self) -> int:
        """Return the total number of question documents."""
        return await self.collection.count_documents({})

    async def update(
        self,
        question_id: str,
        updates: Dict[str, Any],
    ) -> Optional[QuestionDocument]:
        """Apply partial field updates to a question and return the updated document."""
        if not ObjectId.is_valid(question_id):
            return None

        document = await self.collection.find_one_and_update(
            {"_id": ObjectId(question_id)},
            {"$set": updates},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            return None
        return QuestionDocument.from_mongo(document)

    async def delete(self, question_id: str) -> bool:
        """Delete a question by ObjectId string, returning whether one was removed."""
        if not ObjectId.is_valid(question_id):
            return False

        result = await self.collection.delete_one({"_id": ObjectId(question_id)})
        return result.deleted_count > 0