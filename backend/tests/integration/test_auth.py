
import pytest


@pytest.mark.asyncio
async def test_register_user(client):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["email"] == "alice@example.com"
    assert data["display_name"] == "Alice"
    assert data["is_active"] is True

    # Password hashes must never be exposed.
    assert "hashed_password" not in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {
        "email": "alice@example.com",
        "password": "SecurePassword123!",
        "display_name": "Alice",
    }

    first_response = await client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    second_response = await client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


@pytest.mark.asyncio
async def test_register_invalid_password(client):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "short",
            "display_name": "Alice",
        },
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_success(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "nobody@example.com",
            "password": "SomePassword123!",
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user(client):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    login_response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
        },
    )

    token = login_response.json()["access_token"]

    response = await client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["email"] == "alice@example.com"
    assert data["display_name"] == "Alice"


@pytest.mark.asyncio
async def test_get_current_user_without_token(client):
    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_current_user_with_invalid_token(client):
    response = await client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": "Bearer invalid.token.value",
        },
    )

    assert response.status_code == 401
