"""Async integration tests for Question CRUD and pagination endpoints."""

import pytest
from bson import ObjectId
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_and_get_question(client: AsyncClient) -> None:
    """POST /api/v1/questions creates a question wrapped in the standard envelope."""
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
    body = create_resp.json()
    assert body["status"] is True
    assert body["message"] == "Created successfully"
    created = body["data"]
    assert ObjectId.is_valid(created["id"])
    assert created["question"] == "What is the capital of France?"
    assert created["answer"] == "Paris"
    assert created["category"] == "Geography"

    get_resp = await client.get(f"/api/v1/questions/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] is True
    assert get_resp.json()["data"]["id"] == created["id"]


@pytest.mark.asyncio
async def test_list_questions_pagination(client: AsyncClient) -> None:
    """GET /api/v1/questions returns paginated payload inside data."""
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
    assert body["status"] is True
    assert body["message"] == "Fetched successfully"
    page_data = body["data"]
    assert page_data["total"] == 4
    assert page_data["skip"] == 1
    assert page_data["limit"] == 2
    assert [q["question"] for q in page_data["items"]] == ["Question 2?", "Question 3?"]


@pytest.mark.asyncio
async def test_update_question_and_validation(client: AsyncClient) -> None:
    """PATCH /api/v1/questions/{id} updates fields and wraps errors consistently."""
    create_resp = await client.post(
        "/api/v1/questions",
        json={
            "question": "2 + 2 = ?",
            "options": ["3", "4", "5"],
            "answer": "4",
        },
    )
    question_id = create_resp.json()["data"]["id"]

    patch_resp = await client.patch(
        f"/api/v1/questions/{question_id}",
        json={"question": "What is 2 + 2?", "category": "Math"},
    )
    assert patch_resp.status_code == 200
    patch_body = patch_resp.json()
    assert patch_body["status"] is True
    assert patch_body["message"] == "Updated successfully"
    updated = patch_body["data"]
    assert updated["question"] == "What is 2 + 2?"
    assert updated["category"] == "Math"
    assert updated["answer"] == "4"

    bad_answer_resp = await client.patch(
        f"/api/v1/questions/{question_id}",
        json={"answer": "99"},
    )
    assert bad_answer_resp.status_code == 422
    assert bad_answer_resp.json() == {
        "status": False,
        "error": "Answer must match one of the options.",
        "data": None,
    }

    empty_resp = await client.patch(f"/api/v1/questions/{question_id}", json={})
    assert empty_resp.status_code == 422
    assert empty_resp.json()["status"] is False
    assert empty_resp.json()["data"] is None


@pytest.mark.asyncio
async def test_delete_question_and_not_found(client: AsyncClient) -> None:
    """DELETE /api/v1/questions/{id} returns 200 envelope and subsequent GET returns 404."""
    create_resp = await client.post(
        "/api/v1/questions",
        json={
            "question": "Delete me?",
            "options": ["Yes", "No"],
            "answer": "Yes",
        },
    )
    question_id = create_resp.json()["data"]["id"]

    del_resp = await client.delete(f"/api/v1/questions/{question_id}")
    assert del_resp.status_code == 200
    assert del_resp.json() == {
        "status": True,
        "message": "Deleted successfully",
        "data": None,
    }

    get_resp = await client.get(f"/api/v1/questions/{question_id}")
    assert get_resp.status_code == 404
    assert get_resp.json()["status"] is False
    assert get_resp.json()["data"] is None

    del_again_resp = await client.delete(f"/api/v1/questions/{question_id}")
    assert del_again_resp.status_code == 404

    invalid_resp = await client.get("/api/v1/questions/invalid-id")
    assert invalid_resp.status_code == 422
    assert invalid_resp.json()["status"] is False
    assert invalid_resp.json()["data"] is None
