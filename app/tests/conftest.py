"""Pytest fixtures and an in-memory async MongoDB fake for API tests."""

from collections.abc import AsyncGenerator
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import pytest
from bson import ObjectId
from httpx import ASGITransport, AsyncClient
from pymongo import ReturnDocument

from app.core.database import get_db
from app.main import app


@dataclass
class _InsertOneResult:
    inserted_id: ObjectId


@dataclass
class _DeleteResult:
    deleted_count: int


class _FakeCursor:
    """Minimal async cursor supporting sort(), skip(), limit(), and to_list()."""

    def __init__(self, docs: List[Dict[str, Any]]) -> None:
        self._docs = docs
        self._skip = 0
        self._limit: Optional[int] = None

    def sort(self, key: str, direction: int = 1) -> "_FakeCursor":
        reverse = direction < 0
        self._docs = sorted(self._docs, key=lambda d: d[key], reverse=reverse)
        return self

    def skip(self, count: int) -> "_FakeCursor":
        self._skip = count
        return self

    def limit(self, count: int) -> "_FakeCursor":
        self._limit = count
        return self

    async def to_list(self, length: Optional[int] = None) -> List[Dict[str, Any]]:
        end = None
        effective_limit = self._limit if self._limit is not None else length
        if effective_limit is not None:
            end = self._skip + effective_limit
        return [deepcopy(doc) for doc in self._docs[self._skip : end]]


class FakeCollection:
    """In-memory async collection mimicking the Motor collection methods used by repos."""

    def __init__(self) -> None:
        self._docs: List[Dict[str, Any]] = []

    async def insert_one(self, document: Dict[str, Any]) -> _InsertOneResult:
        stored = deepcopy(document)
        stored.setdefault("_id", ObjectId())
        self._docs.append(stored)
        return _InsertOneResult(inserted_id=stored["_id"])

    async def find_one(self, query: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        target_id = query.get("_id")
        for doc in self._docs:
            if doc.get("_id") == target_id:
                return deepcopy(doc)
        return None

    def find(self) -> _FakeCursor:
        return _FakeCursor(list(self._docs))

    async def count_documents(self, _query: Dict[str, Any]) -> int:
        return len(self._docs)

    async def find_one_and_update(
        self,
        query: Dict[str, Any],
        update: Dict[str, Any],
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ) -> Optional[Dict[str, Any]]:
        target_id = query.get("_id")
        for doc in self._docs:
            if doc.get("_id") == target_id:
                before = deepcopy(doc)
                doc.update(deepcopy(update.get("$set", {})))
                return deepcopy(doc) if return_document == ReturnDocument.AFTER else before
        return None

    async def delete_one(self, query: Dict[str, Any]) -> _DeleteResult:
        target_id = query.get("_id")
        for idx, doc in enumerate(self._docs):
            if doc.get("_id") == target_id:
                del self._docs[idx]
                return _DeleteResult(deleted_count=1)
        return _DeleteResult(deleted_count=0)


class FakeDatabase:
    """In-memory async database mapping collection names to FakeCollection."""

    def __init__(self) -> None:
        self._collections: Dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection()
        return self._collections[name]


@pytest.fixture
async def fake_db() -> AsyncGenerator[FakeDatabase, None]:
    """Provide an isolated in-memory MongoDB fake per test."""
    yield FakeDatabase()


@pytest.fixture
async def client(fake_db: FakeDatabase) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to the FastAPI app with overridden DB."""

    async def override_get_db() -> AsyncGenerator[Any, None]:
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()
