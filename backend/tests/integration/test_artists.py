import pytest


@pytest.mark.asyncio
async def test_create_artist(admin_client):

    response = await admin_client.post(
        "/api/v1/artists",
        json={
            "name": "Pink Floyd",
            "sort_name": "Floyd, Pink",
            "biography": "British progressive rock band",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == "Pink Floyd"
    assert data["sort_name"] == "Floyd, Pink"
    assert "id" in data


@pytest.mark.asyncio
async def test_list_artists(
    admin_client,
    authenticated_client,
):

    create_response = await admin_client.post(
        "/api/v1/artists",
        json={"name": "Pink Floyd"},
    )

    assert create_response.status_code == 201

    response = await authenticated_client.get(
        "/api/v1/artists"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Pink Floyd"


@pytest.mark.asyncio
async def test_create_artist_validation(admin_client):

    response = await admin_client.post(
        "/api/v1/artists",
        json={"name": ""},
    )

    assert response.status_code == 422