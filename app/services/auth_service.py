"""Business logic for signup, login and token-based user lookup."""

from typing import Tuple

from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import UserDocument
from app.repositories.user_repo import UserRepository
from app.schemas.auth import LoginRequest, SignupRequest


class AuthError(Exception):
    """Base class for auth errors."""


class UserAlreadyExistsError(AuthError):
    """Raised when signing up with an email or number that is already registered."""


class InvalidCredentialsError(AuthError):
    """Raised when login credentials or a token are invalid."""


class AuthService:
    """Coordinates user registration, login and token validation."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.repo = UserRepository(db)

    async def signup(self, payload: SignupRequest) -> UserDocument:
        """Register a new user with a hashed password."""
        if await self.repo.get_by_email(payload.email):
            raise UserAlreadyExistsError("An account with this email already exists.")
        if await self.repo.get_by_number(payload.number):
            raise UserAlreadyExistsError("An account with this number already exists.")
        try:
            return await self.repo.create(
                email=payload.email,
                number=payload.number,
                password_hash=hash_password(payload.password),
            )
        except DuplicateKeyError as exc:  # concurrent signup hit the unique index
            raise UserAlreadyExistsError("An account with this email or number already exists.") from exc

    async def login(self, payload: LoginRequest) -> Tuple[str, UserDocument]:
        """Verify credentials and return (access_token, user)."""
        user = await self.repo.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")
        return create_access_token(user.id), user

    async def get_user_from_token(self, token: str) -> UserDocument:
        """Resolve the user referenced by a valid access token."""
        user_id = decode_access_token(token)
        if user_id is None:
            raise InvalidCredentialsError("Invalid or expired token.")
        user = await self.repo.get_by_id(user_id)
        if user is None:
            raise InvalidCredentialsError("User for this token no longer exists.")
        return user
