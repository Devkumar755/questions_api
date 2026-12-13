"""Tests for signup, login and route protection."""

from httpx import AsyncClient

from app.core.security import create_access_token

SIGNUP = {"email": "  New.User@Example.com ", "number": "98765 43210", "password": "hunter22"}


async def test_signup_login_and_me(anon_client: AsyncClient) -> None:
    resp = await anon_client.post("/api/v1/auth/signup", json=SIGNUP)
    assert resp.status_code == 201
    user = resp.json()["data"]
    assert user["email"] == "new.user@example.com"
    assert user["number"] == "9876543210"
    assert "password" not in user and "password_hash" not in user

    login = await anon_client.post(
        "/api/v1/auth/login", json={"email": "new.user@example.com", "password": "hunter22"}
    )
    assert login.status_code == 200
    data = login.json()["data"]
    assert data["token_type"] == "bearer"
    assert data["access_token"]

    me = await anon_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["data"]["id"] == user["id"]


async def test_signup_duplicates_and_validation(anon_client: AsyncClient) -> None:
    assert (await anon_client.post("/api/v1/auth/signup", json=SIGNUP)).status_code == 201

    dup_email = await anon_client.post("/api/v1/auth/signup", json={**SIGNUP, "number": "1112223334"})
    assert dup_email.status_code == 409
    assert dup_email.json()["status"] is False

    dup_number = await anon_client.post("/api/v1/auth/signup", json={**SIGNUP, "email": "x@y.com"})
    assert dup_number.status_code == 409

    bad = await anon_client.post(
        "/api/v1/auth/signup", json={"email": "nope", "number": "12", "password": "1"}
    )
    assert bad.status_code == 422
    missing = await anon_client.post("/api/v1/auth/signup", json={"email": "a@b.com"})
    assert missing.status_code == 422


async def test_login_wrong_password(anon_client: AsyncClient) -> None:
    await anon_client.post("/api/v1/auth/signup", json=SIGNUP)
    resp = await anon_client.post(
        "/api/v1/auth/login", json={"email": "new.user@example.com", "password": "wrong!!"}
    )
    assert resp.status_code == 401
    resp = await anon_client.post(
        "/api/v1/auth/login", json={"email": "ghost@example.com", "password": "hunter22"}
    )
    assert resp.status_code == 401


async def test_protected_routes_require_token(anon_client: AsyncClient) -> None:
    for method, url in [
        ("GET", "/api/v1/questions"),
        ("POST", "/api/v1/questions"),
        ("POST", "/api/v1/game/start"),
        ("GET", "/api/v1/game/history"),
        ("GET", "/api/v1/auth/me"),
    ]:
        resp = await anon_client.request(method, url, json={})
        assert resp.status_code == 401, (method, url, resp.text)
        assert resp.json()["status"] is False

    bad = await anon_client.get(
        "/api/v1/questions", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert bad.status_code == 401

    expired = create_access_token("507f1f77bcf86cd799439011", expires_minutes=-1)
    resp = await anon_client.get("/api/v1/questions", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401

    # health stays public
    assert (await anon_client.get("/health")).status_code == 200
