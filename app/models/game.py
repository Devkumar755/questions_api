"""Game session MongoDB document representation and mapping helpers."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Mapping, Optional

GAME_SESSIONS_COLLECTION = "game_sessions"

STATUS_IN_PROGRESS = "in_progress"
STATUS_FINISHED = "finished"


@dataclass
class GameQuestion:
    """A snapshot of a question inside a game session."""

    question_id: str
    question: str
    options: List[str]
    answer: str
    selected_option: Optional[str] = None
    is_correct: Optional[bool] = None

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "GameQuestion":
        return cls(
            question_id=document["question_id"],
            question=document["question"],
            options=list(document.get("options", [])),
            answer=document["answer"],
            selected_option=document.get("selected_option"),
            is_correct=document.get("is_correct"),
        )

    def to_mongo(self) -> Dict[str, Any]:
        return {
            "question_id": self.question_id,
            "question": self.question,
            "options": self.options,
            "answer": self.answer,
            "selected_option": self.selected_option,
            "is_correct": self.is_correct,
        }


@dataclass
class GameSessionDocument:
    """Represents one play-through of a quiz by a user."""

    id: str
    user_id: str
    category: Optional[str]
    status: str
    score: int
    answered_count: int
    total_questions: int
    created_at: datetime
    finished_at: Optional[datetime] = None
    questions: List[GameQuestion] = field(default_factory=list)

    @classmethod
    def from_mongo(cls, document: Mapping[str, Any]) -> "GameSessionDocument":
        return cls(
            id=str(document["_id"]),
            user_id=document["user_id"],
            category=document.get("category"),
            status=document["status"],
            score=document.get("score", 0),
            answered_count=document.get("answered_count", 0),
            total_questions=document["total_questions"],
            created_at=document["created_at"],
            finished_at=document.get("finished_at"),
            questions=[GameQuestion.from_mongo(q) for q in document.get("questions", [])],
        )
