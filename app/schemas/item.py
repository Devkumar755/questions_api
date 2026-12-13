"""Pydantic v2 schemas for Item requests and responses."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ItemBase(BaseModel):
    """Shared Item attributes."""

    name: str = Field(..., min_length=1, max_length=255, description="Item name")
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Optional item description",
    )


class ItemCreate(ItemBase):
    """Payload for creating a new item."""


class ItemUpdate(BaseModel):
    """Payload for partially updating an existing item."""

    name: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated item name",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Updated item description",
    )


class ItemRead(ItemBase):
    """Response representation of a persisted item."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
