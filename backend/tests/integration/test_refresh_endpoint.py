from http.cookies import SimpleCookie

import pytest

from app.core.config import settings
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
)


REFRESH_URL = "/api/v1/auth/refresh"

CSRF_HEADERS = {
    "X-CSRF-Protection": "1",
}


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-CSRF-Protection": "invalid"},
    ],
)
async def test_refresh_invalid_csrf(client, headers):

    response = await client.post(
        REFRESH_URL,
        headers=headers,
    )

    assert response.status_code == 403
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
async def test_refresh_missing_cookie(client):

    response = await client.post(
        REFRESH_URL,
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_malformed_cookie(client):

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    response = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}=invalid-token",
        },
    )

    assert response.status_code == 401

    cookie = SimpleCookie()
    cookie.load(response.headers["set-cookie"])

    assert cookie[cookie_name]["max-age"] == "0"


@pytest.mark.asyncio
async def test_refresh_unknown_token(client):

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    response = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": (
                f"{cookie_name}="
                f"{generate_refresh_token()}"
            ),
        },
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rate_limit(client):

    for _ in range(30):

        response = await client.post(
            REFRESH_URL,
            headers=CSRF_HEADERS,
        )

        assert response.status_code == 401

    response = await client.post(
        REFRESH_URL,
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers
    assert "set-cookie" not in response.headers



@pytest.mark.asyncio
async def test_refresh_rotation_and_reuse(
    client,
    db_session,
):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Refresh rotation requires PostgreSQL"
        )

    payload = {
        "email": "alice@example.com",
        "password": "SecurePassword123!",
    }

    registration = await client.post(
        "/api/v1/auth/register",
        json={
            **payload,
            "display_name": "Alice",
        },
    )

    assert registration.status_code == 201

    login = await client.post(
        "/api/v1/auth/login",
        json=payload,
        headers=CSRF_HEADERS,
    )

    assert login.status_code == 200

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    original_token = login.cookies.get(cookie_name)

    assert original_token is not None

    # Successful refresh.
    refreshed = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={original_token}",
        },
    )

    assert refreshed.status_code == 200

    data = refreshed.json()

    assert "access_token" in data
    assert "refresh_token" not in data
    assert data["token_type"] == "bearer"

    replacement_token = refreshed.cookies.get(
        cookie_name,
    )

    assert replacement_token is not None
    assert replacement_token != original_token

    # New access token must work.
    me = await client.get(
        "/api/v1/auth/me",
        headers={
            "Authorization": (
                f"Bearer {data['access_token']}"
            ),
        },
    )

    assert me.status_code == 200

    # Reuse the old refresh token.
    replay = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={original_token}",
        },
    )

    assert replay.status_code == 401

    cookie = SimpleCookie()
    cookie.load(replay.headers["set-cookie"])

    assert cookie[cookie_name]["max-age"] == "0"

    # The replacement must also be revoked.
    rejected = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={replacement_token}",
        },
    )

    assert rejected.status_code == 401


