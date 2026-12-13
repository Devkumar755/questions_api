"""FastAPI dependency that requires a valid Bearer token."""

from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_db
from app.models.user import UserDocument
from app.services.auth_service import AuthService, InvalidCredentialsError

bearer_scheme = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login")


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncIOMotorDatabase = Depends(get_db),
) -> UserDocument:
    """Return the authenticated user or raise 401."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated. Please login and send 'Authorization: Bearer <token>'.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        return await AuthService(db).get_user_from_token(credentials.credentials)
    except InvalidCredentialsError as exc:
        unauthorized.detail = str(exc)
        raise unauthorized from exc
