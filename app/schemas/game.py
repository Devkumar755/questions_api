"""Pydantic v2 schemas for the quiz game endpoints."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CategoryRead(BaseModel):
    """A question category and how many questions it has."""

    category: str
    question_count: int


class GameStartRequest(BaseModel):
    """Payload to start a new game."""

    category: Optional[str] = Field(
        default=None, max_length=100, description="Only use questions from this category"
    )
    count: int = Field(default=10, ge=1, le=50, description="Number of questions")


class GameQuestionRead(BaseModel):
    """A question as shown to the player. The answer is revealed only once answered."""

    question_id: str
    question: str
    options: List[str]
    selected_option: Optional[str] = None
    is_correct: Optional[bool] = None
    correct_answer: Optional[str] = None


class GameSessionRead(BaseModel):
    """Full state of a game session."""

    id: str
    category: Optional[str]
    status: str
    score: int
    answered_count: int
    total_questions: int
    created_at: datetime
    finished_at: Optional[datetime]
    questions: List[GameQuestionRead]


class AnswerRequest(BaseModel):
    """Payload to answer one question in a game."""

    question_id: str = Field(..., min_length=1)
    selected_option: str = Field(..., min_length=1)


class AnswerResult(BaseModel):
    """Result of answering one question."""

    question_id: str
    selected_option: str
    is_correct: bool
    correct_answer: str
    score: int
    answered_count: int
    total_questions: int
    game_status: str


class GameSummary(BaseModel):
    """Short summary of a game, used in history."""

    id: str
    category: Optional[str]
    status: str
    score: int
    answered_count: int
    total_questions: int
    accuracy: float = Field(..., description="Correct answers / answered questions, 0-100")
    created_at: datetime
    finished_at: Optional[datetime]


class GameHistoryResponse(BaseModel):
    """Paginated list of a user's games."""

    items: List[GameSummary]
    total: int
    skip: int
    limit: int


class LeaderboardEntry(BaseModel):
    """One row of the leaderboard."""

    rank: int
    user_id: str
    player: str = Field(..., description="Masked email of the player")
    total_score: int
    best_score: int
    games_played: int


class PlayerStats(BaseModel):
    """Aggregated stats for the logged-in player (finished games only)."""

    games_played: int
    total_score: int
    best_score: int
    total_answered: int
    accuracy: float
