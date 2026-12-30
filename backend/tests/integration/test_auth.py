
import pytest
from http.cookies import SimpleCookie
from uuid import UUID
from datetime import timedelta

from sqlalchemy import func, select

from app.core.config import settings
from app.db.models import RefreshToken
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)
from app.modules.auth.refresh_tokens import (
    hash_refresh_token,
)


CSRF_HEADERS = {
    "X-CSRF-Protection": "1",
}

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
        headers=CSRF_HEADERS,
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
        headers=CSRF_HEADERS,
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
        headers=CSRF_HEADERS,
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
        headers=CSRF_HEADERS,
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




@pytest.mark.asyncio
async def test_login_issues_refresh_token(client, db_session):
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    assert registration.status_code == 201

    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
        },
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 200

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    raw_token = response.cookies.get(cookie_name)

    assert raw_token is not None
    assert "refresh_token" not in response.json()
    assert response.headers["Cache-Control"] == "no-store"

    cookie = SimpleCookie()
    cookie.load(response.headers["set-cookie"])

    assert cookie[cookie_name]["httponly"]
    assert cookie[cookie_name]["samesite"] == "lax"
    assert (
        cookie[cookie_name]["path"]
        == settings.REFRESH_TOKEN_COOKIE_PATH
    )

    assert bool(cookie[cookie_name]["secure"]) == (
        settings.APP_ENV != "development"
    )

    max_age = int(cookie[cookie_name]["max-age"])

    assert 0 < max_age <= min(
        settings.REFRESH_TOKEN_IDLE_DAYS,
        settings.REFRESH_TOKEN_ABSOLUTE_DAYS,
    ) * 86400

    repository = RefreshTokenRepository(db_session)

    token = await repository.get_by_hash(
        hash_refresh_token(raw_token),
    )

    assert token is not None

    assert token.user_id == UUID(
        registration.json()["id"]
    )

    assert token.token_hash != raw_token
    assert token.revoked_at is None
    assert token.replaced_by_id is None
    assert token.last_used_at is None

    assert (
        token.absolute_expires_at - token.expires_at
        == timedelta(
            days=max(
                settings.REFRESH_TOKEN_ABSOLUTE_DAYS
                - settings.REFRESH_TOKEN_IDLE_DAYS,
                0,
            )
        )
    )



@pytest.mark.asyncio
async def test_logins_create_separate_families(
    client,
    db_session,
):
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "password": "SecurePassword123!",
            "display_name": "Alice",
        },
    )

    payload = {
        "email": "alice@example.com",
        "password": "SecurePassword123!",
    }

    first_response = await client.post(
        "/api/v1/auth/login",
        json=payload,
        headers=CSRF_HEADERS,
    )

    second_response = await client.post(
        "/api/v1/auth/login",
        json=payload,
        headers=CSRF_HEADERS,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    first_token = first_response.cookies.get(cookie_name)
    second_token = second_response.cookies.get(cookie_name)

    assert first_token is not None
    assert second_token is not None
    assert first_token != second_token

    repository = RefreshTokenRepository(db_session)

    first = await repository.get_by_hash(
        hash_refresh_token(first_token),
    )

    second = await repository.get_by_hash(
        hash_refresh_token(second_token),
    )

    assert first is not None
    assert second is not None

    assert first.user_id == second.user_id
    assert first.family_id != second.family_id

    assert first.revoked_at is None
    assert second.revoked_at is None



@pytest.mark.asyncio
async def test_failed_login_creates_no_refresh_token(
    client,
    db_session,
):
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
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 401

    assert response.cookies.get(
        settings.REFRESH_TOKEN_COOKIE_NAME
    ) is None

    result = await db_session.execute(
        select(func.count()).select_from(RefreshToken)
    )

    assert result.scalar_one() == 0


