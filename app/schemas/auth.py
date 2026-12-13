"""Pydantic v2 schemas for signup, login and user responses."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_NUMBER_RE = re.compile(r"^\+?\d{7,15}$")


def _clean_email(value: str) -> str:
    cleaned = value.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Invalid email address")
    return cleaned


class SignupRequest(BaseModel):
    """Payload for creating a new account."""

    email: str = Field(..., max_length=254, examples=["player@example.com"])
    number: str = Field(..., description="Phone number, 7-15 digits, optional leading +", examples=["+919876543210"])
    password: str = Field(..., min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _clean_email(value)

    @field_validator("number")
    @classmethod
    def validate_number(cls, value: str) -> str:
        cleaned = re.sub(r"[\s\-()]", "", value)
        if not _NUMBER_RE.match(cleaned):
            raise ValueError("Number must contain 7-15 digits with an optional leading +")
        return cleaned


class LoginRequest(BaseModel):
    """Payload for logging in."""

    email: str = Field(..., max_length=254, examples=["player@example.com"])
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return value.strip().lower()


class UserRead(BaseModel):
    """Public user representation (never includes the password)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    number: str
    created_at: datetime


class TokenResponse(BaseModel):
    """Access token returned on successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token lifetime in seconds")
    user: UserRead
