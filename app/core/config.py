"""Application configuration loaded from environment variables."""
import os
from functools import lru_cache
from typing import Any, List, Optional
from urllib.parse import quote_plus

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings sourced from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "Question API"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    CORS_ORIGINS: List[str] = Field(default_factory=lambda: ["*"])

    MONGODB_HOST: str = os.getenv("MONGODB_HOST", "localhost")
    MONGODB_PORT: int = os.getenv("MONGODB_PORT", 27017)
    MONGODB_USER: Optional[str] = os.getenv("MONGODB_USER", None)
    MONGODB_PASSWORD: Optional[str] = os.getenv("MONGODB_PASSWORD", None)
    MONGODB_DATABASE: str = os.getenv("MONGODB_DATABASE", "game_537")
    MONGODB_AUTH_SOURCE: str = "admin"
    MONGODB_URL: Optional[str] = os.getenv("MONGODB_URL", None)

    MONGODB_MAX_POOL_SIZE: int = os.getenv("MONGODB_MAX_POOL_SIZE", 100)
    MONGODB_MIN_POOL_SIZE: int = os.getenv("MONGODB_MIN_POOL_SIZE", 10)
    MONGODB_SERVER_SELECTION_TIMEOUT_MS: int = os.getenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", 5000)

    JWT_SECRET_KEY: str = "change-me-in-production-please-use-a-long-random-string"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> List[str]:
        """Accept either a JSON list or a comma-separated string of origins."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                import json

                return list(json.loads(stripped))
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return list(value)

    @property
    def mongodb_url(self) -> str:
        """Build the MongoDB connection URI for Motor."""
        if self.MONGODB_URL:
            return self.MONGODB_URL

        if self.MONGODB_USER:
            user = quote_plus(self.MONGODB_USER)
            password = quote_plus(self.MONGODB_PASSWORD or "")
            credentials = f"{user}:{password}@" if password else f"{user}@"
            return (
                f"mongodb://{credentials}{self.MONGODB_HOST}:{self.MONGODB_PORT}"
                f"/{self.MONGODB_DATABASE}?authSource={quote_plus(self.MONGODB_AUTH_SOURCE)}"
            )

        return f"mongodb://{self.MONGODB_HOST}:{self.MONGODB_PORT}"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
