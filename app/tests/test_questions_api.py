"""Async integration tests for Question CRUD and pagination endpoints."""

import pytest
from bson import ObjectId
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_and_get_question(client: AsyncClient) -> None:
    """POST /api/v1/questions creates a question retrievable via GET."""
    create_resp = await client.post(
        "/api/v1/questions",
        json={
            "question": "  What is the capital of France?  ",
            "options": ["Berlin", "Madrid", "Paris", "Rome"],
            "answer": "Paris",
            "category": "Geography",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert ObjectId.is_valid(created["id"])
    assert created["question"] == "What is the capital of France?"
    assert created["answer"] == "Paris"
    assert created["category"] == "Geography"

    get_resp = await client.get(f"/api/v1/questions/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == created["id"]


@pytest.mark.asyncio
async def test_list_questions_pagination(client: AsyncClient) -> None:
    """GET /api/v1/questions returns paginated items and total count."""
    for idx in range(1, 5):
        resp = await client.post(
            "/api/v1/questions",
            json={
                "question": f"Question {idx}?",
                "options": ["A", "B"],
                "answer": "A",
            },
        )
        assert resp.status_code == 201

    page_resp = await client.get("/api/v1/questions?skip=1&limit=2")
    assert page_resp.status_code == 200
    body = page_resp.json()
    assert body["total"] == 4
    assert body["skip"] == 1
    assert body["limit"] == 2
    assert [q["question"] for q in body["items"]] == ["Question 2?", "Question 3?"]


@pytest.mark.asyncio
async def test_update_question_and_validation(client: AsyncClient) -> None:
    """PATCH /api/v1/questions/{id} updates fields and validates answer against options."""
    create_resp = await client.post(
        "/api/v1/questions",
        json={
            "question": "2 + 2 = ?",
            "options": ["3", "4", "5"],
            "answer": "4",
        },
    )
    question_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/api/v1/questions/{question_id}",
        json={"question": "What is 2 + 2?", "category": "Math"},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["question"] == "What is 2 + 2?"
    assert updated["category"] == "Math"
    assert updated["answer"] == "4"

    bad_answer_resp = await client.patch(
        f"/api/v1/questions/{question_id}",
        json={"answer": "99"},
    )
    assert bad_answer_resp.status_code == 422

    empty_resp = await client.patch(f"/api/v1/questions/{question_id}", json={})
    assert empty_resp.status_code == 422


@pytest.mark.asyncio
async def test_delete_question_and_not_found(client: AsyncClient) -> None:
    """DELETE /api/v1/questions/{id} removes the question and subsequent GET returns 404."""
    create_resp = await client.post(
        "/api/v1/questions",
        json={
            "question": "Delete me?",
            "options": ["Yes", "No"],
            "answer": "Yes",
        },
    )
    question_id = create_resp.json()["id"]

    del_resp = await client.delete(f"/api/v1/questions/{question_id}")
    assert del_resp.status_code == 204

    get_resp = await client.get(f"/api/v1/questions/{question_id}")
    assert get_resp.status_code == 404

    del_again_resp = await client.delete(f"/api/v1/questions/{question_id}")
    assert del_again_resp.status_code == 404

    invalid_resp = await client.get("/api/v1/questions/invalid-id")
    assert invalid_resp.status_code == 422
