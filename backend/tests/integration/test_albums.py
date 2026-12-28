
import pytest


@pytest.mark.asyncio
async def test_create_album(client):
    artist_response = await client.post(
        "/api/v1/artists",
        json={"name": "Pink Floyd"},
    )

    artist_id = artist_response.json()["id"]

    response = await client.post(
        "/api/v1/albums",
        json={
            "title": "The Dark Side of the Moon",
            "release_year": 1973,
            "artist_id": artist_id,
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "The Dark Side of the Moon"
    assert data["release_year"] == 1973
    assert data["artist_id"] == artist_id


@pytest.mark.asyncio
async def test_list_albums(client):
    response = await client.get("/api/v1/albums")

    assert response.status_code == 200
    assert response.json() == []
