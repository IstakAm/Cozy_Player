import pytest

from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from app.modules.auth.role_service import RoleManagementService



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/v1/artists",
        "/api/v1/albums",
        "/api/v1/tracks",
        "/api/v1/tracks/11111111-1111-4111-8111-111111111111",
        "/api/v1/tracks/11111111-1111-4111-8111-111111111111/stream",
    ],
)
async def test_anonymous_read_access_denied(
    client,
    endpoint,
):

    response = await client.get(endpoint)

    assert response.status_code == 401



@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint",
    [
        "/api/v1/artists",
        "/api/v1/albums",
        "/api/v1/tracks",
    ],
)
async def test_authenticated_read_access_allowed(
    authenticated_client,
    endpoint,
):

    response = await authenticated_client.get(endpoint)

    assert response.status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint, payload",
    [
        (
            "/api/v1/artists",
            {"name": "Test Artist"},
        ),
        (
            "/api/v1/albums",
            {"title": "Test Album"},
        ),
    ],
)
async def test_anonymous_write_access_denied(
    client,
    endpoint,
    payload,
):

    response = await client.post(
        endpoint,
        json=payload,
    )

    assert response.status_code == 401

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint, payload",
    [
        (
            "/api/v1/artists",
            {"name": "Test Artist"},
        ),
        (
            "/api/v1/albums",
            {"title": "Test Album"},
        ),
    ],
)
async def test_regular_user_write_access_denied(
    authenticated_client,
    endpoint,
    payload,
):

    response = await authenticated_client.post(
        endpoint,
        json=payload,
    )

    assert response.status_code == 403



@pytest.mark.asyncio
async def test_regular_user_upload_denied(
    authenticated_client,
):

    response = await authenticated_client.post(
        "/api/v1/tracks/upload",
        files={
            "file": (
                "test.mp3",
                b"test-content",
                "audio/mpeg",
            ),
        },
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_demotion_with_existing_token(
    admin_client,
    db_session,
):

    first_response = await admin_client.post(
        "/api/v1/artists",
        json={"name": "First Artist"},
    )

    assert first_response.status_code == 201

    me_response = await admin_client.get(
        "/api/v1/auth/me"
    )

    assert me_response.status_code == 200

    email = me_response.json()["email"]

    service = RoleManagementService(
        db=db_session,
        user_repository=UserRepository(db_session),
        role_repository=RoleRepository(db_session),
    )

    await service.revoke_admin(email)

    second_response = await admin_client.post(
        "/api/v1/artists",
        json={"name": "Second Artist"},
    )

    assert second_response.status_code == 403

    read_response = await admin_client.get(
        "/api/v1/artists"
    )

    assert read_response.status_code == 200