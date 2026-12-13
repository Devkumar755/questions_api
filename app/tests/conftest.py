"""Pytest fixtures and an in-memory async MongoDB fake for API tests."""

from collections.abc import AsyncGenerator
from copy import deepcopy
from dataclasses import dataclass
import random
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


def _matches(doc: Dict[str, Any], query: Optional[Dict[str, Any]]) -> bool:
    """Support plain equality and {"$ne": value} filters."""
    for key, expected in (query or {}).items():
        actual = doc.get(key)
        if isinstance(expected, dict) and "$ne" in expected:
            if actual == expected["$ne"]:
                return False
        elif actual != expected:
            return False
    return True


def _sort_docs(docs: List[Dict[str, Any]], spec: Dict[str, int]) -> List[Dict[str, Any]]:
    for key, direction in reversed(list(spec.items())):
        docs = sorted(docs, key=lambda d: d.get(key), reverse=direction < 0)
    return docs


def _group(docs: List[Dict[str, Any]], spec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Support $group with "_id": "$field" and $sum / $max accumulators."""
    group_field = spec["_id"].lstrip("$")
    groups: Dict[Any, Dict[str, Any]] = {}
    for doc in docs:
        key = doc.get(group_field)
        row = groups.setdefault(key, {"_id": key})
        for out_field, acc in spec.items():
            if out_field == "_id":
                continue
            (op, arg), = acc.items()
            value = doc.get(arg.lstrip("$")) if isinstance(arg, str) else arg
            if op == "$sum":
                row[out_field] = row.get(out_field, 0) + value
            elif op == "$max":
                row[out_field] = value if out_field not in row else max(row[out_field], value)
            else:
                raise NotImplementedError(op)
    return list(groups.values())


class _FakeCursor:
    """Minimal async cursor supporting sort(), skip(), limit(), and to_list()."""

    def __init__(self, docs: List[Dict[str, Any]]) -> None:
        self._docs = docs
        self._skip = 0
        self._limit: Optional[int] = None

    def sort(self, key: str, direction: int = 1) -> "_FakeCursor":
        self._docs = _sort_docs(self._docs, {key: direction})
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
        for doc in self._docs:
            if _matches(doc, query):
                return deepcopy(doc)
        return None

    def find(self, query: Optional[Dict[str, Any]] = None) -> _FakeCursor:
        return _FakeCursor([d for d in self._docs if _matches(d, query)])

    async def count_documents(self, query: Dict[str, Any]) -> int:
        return sum(1 for d in self._docs if _matches(d, query))

    async def find_one_and_update(
        self,
        query: Dict[str, Any],
        update: Dict[str, Any],
        return_document: ReturnDocument = ReturnDocument.BEFORE,
    ) -> Optional[Dict[str, Any]]:
        for doc in self._docs:
            if _matches(doc, query):
                before = deepcopy(doc)
                doc.update(deepcopy(update.get("$set", {})))
                return deepcopy(doc) if return_document == ReturnDocument.AFTER else before
        return None

    async def delete_one(self, query: Dict[str, Any]) -> _DeleteResult:
        for idx, doc in enumerate(self._docs):
            if _matches(doc, query):
                del self._docs[idx]
                return _DeleteResult(deleted_count=1)
        return _DeleteResult(deleted_count=0)

    def aggregate(self, pipeline: List[Dict[str, Any]]) -> _FakeCursor:
        """Support the $match, $sample, $group, $sort and $limit stages."""
        docs = [deepcopy(d) for d in self._docs]
        for stage in pipeline:
            (op, arg), = stage.items()
            if op == "$match":
                docs = [d for d in docs if _matches(d, arg)]
            elif op == "$sample":
                docs = random.sample(docs, min(arg["size"], len(docs)))
            elif op == "$group":
                docs = _group(docs, arg)
            elif op == "$sort":
                docs = _sort_docs(docs, arg)
            elif op == "$limit":
                docs = docs[:arg]
            else:
                raise NotImplementedError(op)
        return _FakeCursor(docs)


class FakeDatabase:
    """In-memory async database mapping collection names to FakeCollection."""

    def __init__(self) -> None:
        self._collections: Dict[str, FakeCollection] = {}

    def __getitem__(self, name: str) -> FakeCollection:
        if name not in self._collections:
            self._collections[name] = FakeCollection()
        return self._collections[name]


TEST_USER = {"email": "player@example.com", "number": "+919876543210", "password": "secret123"}


async def signup_and_login(ac: AsyncClient, user: Dict[str, str]) -> str:
    """Create an account and return its access token."""
    resp = await ac.post("/api/v1/auth/signup", json=user)
    assert resp.status_code == 201, resp.text
    resp = await ac.post(
        "/api/v1/auth/login", json={"email": user["email"], "password": user["password"]}
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["access_token"]


@pytest.fixture
async def fake_db() -> AsyncGenerator[FakeDatabase, None]:
    """Provide an isolated in-memory MongoDB fake per test."""
    yield FakeDatabase()


@pytest.fixture
async def anon_client(fake_db: FakeDatabase) -> AsyncGenerator[AsyncClient, None]:
    """HTTPX AsyncClient wired to the app with overridden DB and no auth header."""

    async def override_get_db() -> AsyncGenerator[Any, None]:
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def client(anon_client: AsyncClient) -> AsyncGenerator[AsyncClient, None]:
    """Client already signed up + logged in (Authorization header set)."""
    token = await signup_and_login(anon_client, TEST_USER)
    anon_client.headers["Authorization"] = f"Bearer {token}"
    yield anon_client
