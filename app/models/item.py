"""Item MongoDB document representation and mapping helpers."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, Optional

ITEMS_COLLECTION = "items"


@dataclass
class ItemDocument:
    """Represents an item document stored in MongoDB."""

    id: str
    name: str
    description: Optional[str]
    created_at: datetime

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "ItemDocument":
        """Convert a raw MongoDB document into an ItemDocument."""
        return cls(
            id=str(document["_id"]),
            name=document["name"],
            description=document.get("description"),
            created_at=document["created_at"],
        )
