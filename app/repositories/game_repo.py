"""Async MongoDB (Motor) repository for game sessions."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import DESCENDING, ReturnDocument

from app.models.game import (
    GAME_SESSIONS_COLLECTION,
    STATUS_FINISHED,
    STATUS_IN_PROGRESS,
    GameQuestion,
    GameSessionDocument,
)


class GameRepository:
    """Encapsulates async Motor queries for the game_sessions collection."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db[GAME_SESSIONS_COLLECTION]

    async def create(
        self,
        *,
        user_id: str,
        category: Optional[str],
        questions: List[GameQuestion],
    ) -> GameSessionDocument:
        """Insert a new in-progress game session."""
        created_at = datetime.now(timezone.utc)
        document: Dict[str, Any] = {
            "user_id": user_id,
            "category": category,
            "status": STATUS_IN_PROGRESS,
            "score": 0,
            "answered_count": 0,
            "total_questions": len(questions),
            "created_at": created_at,
            "finished_at": None,
            "questions": [q.to_mongo() for q in questions],
        }
        result = await self.collection.insert_one(document)
        document["_id"] = result.inserted_id
        return GameSessionDocument.from_mongo(document)

    async def get_for_user(self, game_id: str, user_id: str) -> Optional[GameSessionDocument]:
        """Fetch a session owned by the given user."""
        if not ObjectId.is_valid(game_id):
            return None
        document = await self.collection.find_one(
            {"_id": ObjectId(game_id), "user_id": user_id}
        )
        return GameSessionDocument.from_mongo(document) if document else None

    async def save_progress(
        self,
        session: GameSessionDocument,
        *,
        expected_answered_count: int,
    ) -> Optional[GameSessionDocument]:
        """Persist answers/score/status with optimistic locking.

        The update only applies if `answered_count` still equals
        `expected_answered_count`, so two concurrent answers can't both win.
        Returns None if the session changed in the meantime.
        """
        document = await self.collection.find_one_and_update(
            {
                "_id": ObjectId(session.id),
                "user_id": session.user_id,
                "status": STATUS_IN_PROGRESS,
                "answered_count": expected_answered_count,
            },
            {
                "$set": {
                    "questions": [q.to_mongo() for q in session.questions],
                    "score": session.score,
                    "answered_count": session.answered_count,
                    "status": session.status,
                    "finished_at": session.finished_at,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        return GameSessionDocument.from_mongo(document) if document else None

    async def list_for_user(
        self, user_id: str, *, skip: int, limit: int
    ) -> List[GameSessionDocument]:
        """Return a user's sessions, newest first."""
        cursor = (
            self.collection.find({"user_id": user_id})
            .sort("created_at", DESCENDING)
            .skip(skip)
            .limit(limit)
        )
        documents = await cursor.to_list(length=limit)
        return [GameSessionDocument.from_mongo(d) for d in documents]

    async def count_for_user(self, user_id: str) -> int:
        return await self.collection.count_documents({"user_id": user_id})

    async def leaderboard(self, *, limit: int) -> List[Dict[str, Any]]:
        """Aggregate finished games per user, ordered by total score."""
        pipeline: List[Dict[str, Any]] = [
            {"$match": {"status": STATUS_FINISHED}},
            {
                "$group": {
                    "_id": "$user_id",
                    "total_score": {"$sum": "$score"},
                    "best_score": {"$max": "$score"},
                    "games_played": {"$sum": 1},
                }
            },
            {"$sort": {"total_score": -1, "best_score": -1}},
            {"$limit": limit},
        ]
        return await self.collection.aggregate(pipeline).to_list(length=limit)

    async def stats_for_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Aggregate finished-game stats for a single user."""
        pipeline: List[Dict[str, Any]] = [
            {"$match": {"status": STATUS_FINISHED, "user_id": user_id}},
            {
                "$group": {
                    "_id": "$user_id",
                    "games_played": {"$sum": 1},
                    "total_score": {"$sum": "$score"},
                    "best_score": {"$max": "$score"},
                    "total_answered": {"$sum": "$answered_count"},
                }
            },
        ]
        rows = await self.collection.aggregate(pipeline).to_list(length=1)
        return rows[0] if rows else None
