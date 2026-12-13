"""User MongoDB document representation and mapping helpers."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

USERS_COLLECTION = "users"


@dataclass
class UserDocument:
    """Represents a user document stored in MongoDB."""

    id: str
    email: str
    number: str
    password_hash: str
    created_at: datetime

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "UserDocument":
        """Convert a raw MongoDB document into a UserDocument."""
        return cls(
            id=str(document["_id"]),
            email=document["email"],
            number=document["number"],
            password_hash=document["password_hash"],
            created_at=document["created_at"],
        )
