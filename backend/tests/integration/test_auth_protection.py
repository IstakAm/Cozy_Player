import pytest


CSRF_HEADERS = {
    "X-CSRF-Protection": "1",
}


@pytest.mark.asyncio
async def test_registration_rate_limit(client):

    for i in range(5):

        response = await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"user{i}@example.com",
                "password": "SecurePassword123!",
                "display_name": f"User {i}",
            },
        )

        assert response.status_code == 201

    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "sixth@example.com",
            "password": "SecurePassword123!",
            "display_name": "Sixth User",
        },
    )

    assert response.status_code == 429
    assert "Retry-After" in response.headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-CSRF-Protection": "invalid"},
    ],
)
async def test_login_requires_csrf(
    client,
    headers,
):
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
        headers=headers,
    )

    assert response.status_code == 403
    assert "set-cookie" not in response.headers
    assert "access_token" not in response.json()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "password",
    [
        "",
        "a" * 129,
    ],
)
async def test_login_password_length_validation(
    client,
    password,
):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": password,
        },
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 422



@pytest.mark.asyncio
async def test_login_short_password_is_valid_input(
    client,
):
    response = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "alice@example.com",
            "password": "a",
        },
        headers=CSRF_HEADERS,
    )

    assert response.status_code == 401