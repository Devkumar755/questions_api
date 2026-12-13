"""Pydantic v2 schemas for Question requests and responses."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class QuestionCreate(BaseModel):
    """Payload for inserting a new question."""

    question: str = Field(..., min_length=3, max_length=500, description="Question text")
    options: List[str] = Field(..., min_length=2, max_length=6, description="Answer choices")
    answer: str = Field(..., min_length=1, description="Correct option")
    category: Optional[str] = Field(default=None, max_length=100, description="Optional category")


class QuestionUpdate(BaseModel):
    """Payload for partially updating an existing question."""

    question: Optional[str] = Field(
        default=None,
        min_length=3,
        max_length=500,
        description="Updated question text",
    )
    options: Optional[List[str]] = Field(
        default=None,
        min_length=2,
        max_length=6,
        description="Updated answer choices",
    )
    answer: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Updated correct option",
    )
    category: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Updated category",
    )


class QuestionRead(QuestionCreate):
    """Response returned after saving/reading a question."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime


class QuestionListResponse(BaseModel):
    """Paginated list of questions."""

    items: List[QuestionRead]
    total: int
    skip: int
    limit: int



class QuestionListResponse(BaseModel):
    """Paginated list of questions."""

    items: List[QuestionRead]
    total: int
    skip: int
    limit: int