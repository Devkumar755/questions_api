"""Question MongoDB document representation and mapping helpers."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, Mapping, Optional

QUESTIONS_COLLECTION = "questions"


@dataclass
class QuestionDocument:
    """Represents a question document stored in MongoDB."""

    id: str
    question: str
    options: List[str]
    answer: str
    category: Optional[str]
    created_at: datetime

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "QuestionDocument":
        """Convert a raw MongoDB document into a QuestionDocument."""
        return cls(
            id=str(document["_id"]),
            question=document["question"],
            options=list(document.get("options", [])),
            answer=document["answer"],
            category=document.get("category"),
            created_at=document["created_at"],
        )