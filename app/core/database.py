"""Async MongoDB (Motor) client, database dependency, and lifecycle helpers."""

from collections.abc import AsyncGenerator

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

client: AsyncIOMotorClient = AsyncIOMotorClient(
    settings.mongodb_url,
    maxPoolSize=settings.MONGODB_MAX_POOL_SIZE,
    minPoolSize=settings.MONGODB_MIN_POOL_SIZE,
    serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
    tz_aware=True,
)


def get_database() -> AsyncIOMotorDatabase:
    """Return the configured MongoDB database instance."""
    return client[settings.MONGODB_DATABASE]


async def get_db() -> AsyncGenerator[AsyncIOMotorDatabase, None]:
    """Yield the MongoDB database instance per request."""
    yield get_database()


async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Create MongoDB collection indexes."""
    await db["users"].create_index("email", unique=True)
    await db["users"].create_index("number", unique=True)
    await db["questions"].create_index("category")
    await db["game_sessions"].create_index([("user_id", 1), ("created_at", -1)])
    await db["game_sessions"].create_index("status")


async def close_mongo_connection() -> None:
    """Close the Motor client and release connection pool resources."""
    client.close()
