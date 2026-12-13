"""Async integration tests for health and Item CRUD endpoints."""

import pytest
from bson import ObjectId
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient) -> None:
    """GET /health returns 200 OK with service status."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_create_and_get_item(client: AsyncClient) -> None:
    """POST /api/v1/items creates an item retrievable via GET."""
    create_resp = await client.post(
        "/api/v1/items",
        json={"name": "  Starter Item  ", "description": "  First item  "},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert ObjectId.is_valid(created["id"])
    assert created["name"] == "Starter Item"
    assert created["description"] == "First item"
    assert "created_at" in created

    get_resp = await client.get(f"/api/v1/items/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Starter Item"


@pytest.mark.asyncio
async def test_create_item_rejects_blank_name(client: AsyncClient) -> None:
    """POST /api/v1/items returns 422 when name is whitespace only."""
    response = await client.post(
        "/api/v1/items",
        json={"name": "   ", "description": "Invalid"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_item_invalid_object_id(client: AsyncClient) -> None:
    """GET /api/v1/items/{id} returns 422 for a malformed ObjectId."""
    response = await client.get("/api/v1/items/not-an-object-id")
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_items_pagination(client: AsyncClient) -> None:
    """GET /api/v1/items supports skip and limit pagination."""
    for idx in range(1, 4):
        resp = await client.post("/api/v1/items", json={"name": f"Item {idx}"})
        assert resp.status_code == 201

    list_resp = await client.get("/api/v1/items?skip=1&limit=2")
    assert list_resp.status_code == 200
    items = list_resp.json()
    assert len(items) == 2
    assert [item["name"] for item in items] == ["Item 2", "Item 3"]


@pytest.mark.asyncio
async def test_update_item(client: AsyncClient) -> None:
    """PATCH /api/v1/items/{id} updates fields and validates input."""
    create_resp = await client.post(
        "/api/v1/items",
        json={"name": "Original", "description": "Old desc"},
    )
    item_id = create_resp.json()["id"]

    patch_resp = await client.patch(
        f"/api/v1/items/{item_id}",
        json={"name": "Updated Name"},
    )
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["name"] == "Updated Name"
    assert updated["description"] == "Old desc"

    empty_patch = await client.patch(f"/api/v1/items/{item_id}", json={})
    assert empty_patch.status_code == 422


@pytest.mark.asyncio
async def test_delete_item_and_not_found(client: AsyncClient) -> None:
    """DELETE /api/v1/items/{id} removes the item and subsequent GET returns 404."""
    create_resp = await client.post("/api/v1/items", json={"name": "To Delete"})
    item_id = create_resp.json()["id"]

    delete_resp = await client.delete(f"/api/v1/items/{item_id}")
    assert delete_resp.status_code == 204

    get_resp = await client.get(f"/api/v1/items/{item_id}")
    assert get_resp.status_code == 404

    delete_again_resp = await client.delete(f"/api/v1/items/{item_id}")
    assert delete_again_resp.status_code == 404

    missing_id = str(ObjectId())
    missing_resp = await client.get(f"/api/v1/items/{missing_id}")
    assert missing_resp.status_code == 404
