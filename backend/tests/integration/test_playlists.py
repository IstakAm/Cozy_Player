import pytest


@pytest.mark.asyncio
async def test_create_playlist(authenticated_client):

    response = await authenticated_client.post(
        "/api/v1/playlists",
        json={"name": "Rock Music"},
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Rock Music"
    assert data["is_public"] is False
    assert "id" in data


@pytest.mark.asyncio
async def test_list_playlists(authenticated_client):

    created = await authenticated_client.post(
        "/api/v1/playlists",
        json={"name": "Jazz"},
    )

    assert created.status_code == 201

    response = await authenticated_client.get(
        "/api/v1/playlists"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Jazz"


@pytest.mark.asyncio
async def test_playlist_detail(authenticated_client):

    created = await authenticated_client.post(
        "/api/v1/playlists",
        json={"name": "Rock"},
    )

    assert created.status_code == 201

    playlist_id = created.json()["id"]

    response = await authenticated_client.get(
        f"/api/v1/playlists/{playlist_id}"
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Rock"
    assert response.json()["entries"] == []


@pytest.mark.asyncio
async def test_update_playlist(authenticated_client):

    created = await authenticated_client.post(
        "/api/v1/playlists",
        json={
            "name": "Old Name",
            "description": "Original description",
        },
    )

    assert created.status_code == 201

    playlist_id = created.json()["id"]

    response = await authenticated_client.patch(
        f"/api/v1/playlists/{playlist_id}",
        json={
            "name": "New Name",
            "is_public": True,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "New Name"
    assert data["is_public"] is True
    assert data["description"] == "Original description"


@pytest.mark.asyncio
async def test_delete_playlist(authenticated_client):

    created = await authenticated_client.post(
        "/api/v1/playlists",
        json={"name": "Delete Me"},
    )

    assert created.status_code == 201

    playlist_id = created.json()["id"]

    response = await authenticated_client.delete(
        f"/api/v1/playlists/{playlist_id}"
    )

    assert response.status_code == 204

    response = await authenticated_client.get(
        f"/api/v1/playlists/{playlist_id}"
    )

    assert response.status_code == 404




@pytest.mark.asyncio
async def test_playlist_visibility_changes(
    authenticated_client,
    admin_client,
):

    created = await authenticated_client.post(
        "/api/v1/playlists",
        json={
            "name": "Shared Music",
            "is_public": False,
        },
    )

    assert created.status_code == 201

    playlist_id = created.json()["id"]
    url = f"/api/v1/playlists/{playlist_id}"

    # Private: another user cannot access.
    response = await admin_client.get(url)

    assert response.status_code == 404

    # Make the playlist public.
    response = await authenticated_client.patch(
        url,
        json={"is_public": True},
    )

    assert response.status_code == 200

    # Public: another user can access.
    response = await admin_client.get(url)

    assert response.status_code == 200

    # Public playlists are not globally listed.
    response = await admin_client.get(
        "/api/v1/playlists"
    )

    assert response.status_code == 200
    assert response.json() == []

    # Administrator cannot modify another user's playlist.
    response = await admin_client.patch(
        url,
        json={"name": "Unauthorized Change"},
    )

    assert response.status_code == 404

    # Administrator cannot delete it either.
    response = await admin_client.delete(url)

    assert response.status_code == 404

    # Change visibility back to private.
    response = await authenticated_client.patch(
        url,
        json={"is_public": False},
    )

    assert response.status_code == 200

    response = await admin_client.get(url)

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_anonymous_playlist_access_denied(
    client,
):

    response = await client.get(
        "/api/v1/playlists"
    )

    assert response.status_code == 401