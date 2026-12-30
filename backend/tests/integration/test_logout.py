from http.cookies import SimpleCookie

import pytest

from app.core.config import settings
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
)


LOGOUT_URL = "/api/v1/auth/logout"
REFRESH_URL = "/api/v1/auth/refresh"

CSRF_HEADERS = {
    "X-CSRF-Protection": "1",
}


@pytest.mark.asyncio
async def test_logout_requires_csrf(client):

    response = await client.post(LOGOUT_URL)

    assert response.status_code == 403
    assert "set-cookie" not in response.headers


@pytest.mark.asyncio
async def test_logout_without_cookie(client):

    response = await client.post(
        LOGOUT_URL,
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 204
    assert response.content == b""

    cookie = SimpleCookie()
    cookie.load(response.headers["set-cookie"])

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    assert cookie[cookie_name]["max-age"] == "0"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_token",
    [
        "invalid-token",
        generate_refresh_token(),
    ],
)
async def test_logout_invalid_token(client, raw_token):

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    response = await client.post(
        LOGOUT_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={raw_token}",
        },
    )

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_logout_rate_limit(client):

    for _ in range(30):
        response = await client.post(
            LOGOUT_URL,
            headers=CSRF_HEADERS,
        )

        assert response.status_code == 204

    response = await client.post(
        LOGOUT_URL,
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers



@pytest.mark.asyncio
async def test_logout_revokes_only_current_family(
    client,
    db_session,
):

    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Refresh-token locking requires PostgreSQL"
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

    first_login = await client.post(
        "/api/v1/auth/login",
        json=payload,
        headers=CSRF_HEADERS,
    )

    second_login = await client.post(
        "/api/v1/auth/login",
        json=payload,
        headers=CSRF_HEADERS,
    )

    assert first_login.status_code == 200
    assert second_login.status_code == 200

    cookie_name = settings.REFRESH_TOKEN_COOKIE_NAME

    first_token = first_login.cookies.get(cookie_name)
    second_token = second_login.cookies.get(cookie_name)

    assert first_token is not None
    assert second_token is not None
    assert first_token != second_token

    # Logout from the first session.
    logout = await client.post(
        LOGOUT_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={first_token}",
        },
    )

    assert logout.status_code == 204

    # The first session must no longer work.
    first_refresh = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={first_token}",
        },
    )

    assert first_refresh.status_code == 401

    # The second session must remain valid.
    second_refresh = await client.post(
        REFRESH_URL,
        headers={
            **CSRF_HEADERS,
            "Cookie": f"{cookie_name}={second_token}",
        },
    )

    assert second_refresh.status_code == 200