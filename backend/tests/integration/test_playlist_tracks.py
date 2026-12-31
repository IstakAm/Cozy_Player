from uuid import uuid4

import pytest

from app.db.models import Artist, Track


async def create_track(db, title="Test Track"):

    identifier = uuid4()

    track = Track(
        title=title,
        duration_ms=1000,
        original_filename=f"{identifier}.mp3",
        storage_object_key=f"audio/{identifier}.mp3",
        mime_type="audio/mpeg",
        file_size=100,
        artists=[
            Artist(name="Test Artist")
        ],
    )

    db.add(track)

    await db.flush()
    await db.commit()

    return track


async def create_playlist(
    client,
    is_public=False,
):

    response = await client.post(
        "/api/v1/playlists",
        json={
            "name": "Test Playlist",
            "is_public": is_public,
        },
    )

    assert response.status_code == 201

    return response.json()["id"]




@pytest.mark.asyncio
async def test_add_tracks_to_playlist(
    authenticated_client,
    db_session,
):

    first = await create_track(
        db_session,
        "First Track",
    )

    second = await create_track(
        db_session,
        "Second Track",
    )

    playlist_id = await create_playlist(
        authenticated_client,
    )

    url = f"/api/v1/playlists/{playlist_id}/tracks"

    response = await authenticated_client.post(
        url,
        json={"track_id": str(first.id)},
    )

    assert response.status_code == 201
    assert response.json()["position"] == 1
    assert response.json()["track"]["title"] == "First Track"

    assert (
        response.json()["track"]["artists"][0]["name"]
        == "Test Artist"
    )

    response = await authenticated_client.post(
        url,
        json={"track_id": str(second.id)},
    )

    assert response.status_code == 201
    assert response.json()["position"] == 2

    response = await authenticated_client.get(
        f"/api/v1/playlists/{playlist_id}"
    )

    assert response.status_code == 200

    entries = response.json()["entries"]

    assert len(entries) == 2

    assert entries[0]["track_id"] == str(first.id)
    assert entries[0]["position"] == 1

    assert entries[1]["track_id"] == str(second.id)
    assert entries[1]["position"] == 2



@pytest.mark.asyncio
async def test_duplicate_playlist_track_rejected(
    authenticated_client,
    db_session,
):

    track = await create_track(db_session)

    playlist_id = await create_playlist(
        authenticated_client,
    )

    url = f"/api/v1/playlists/{playlist_id}/tracks"

    payload = {"track_id": str(track.id)}

    response = await authenticated_client.post(
        url,
        json=payload,
    )

    assert response.status_code == 201

    response = await authenticated_client.post(
        url,
        json=payload,
    )

    assert response.status_code == 409



@pytest.mark.asyncio
async def test_add_nonexistent_track(
    authenticated_client,
):

    playlist_id = await create_playlist(
        authenticated_client,
    )

    response = await authenticated_client.post(
        f"/api/v1/playlists/{playlist_id}/tracks",
        json={"track_id": str(uuid4())},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Track not found"



@pytest.mark.asyncio
async def test_nonowner_cannot_add_track(
    authenticated_client,
    admin_client,
    db_session,
):

    track = await create_track(db_session)

    playlist_id = await create_playlist(
        authenticated_client,
        is_public=True,
    )

    response = await admin_client.post(
        f"/api/v1/playlists/{playlist_id}/tracks",
        json={"track_id": str(track.id)},
    )

    assert response.status_code == 404





@pytest.mark.asyncio
async def test_remove_middle_track_compacts_positions(
    authenticated_client,
    db_session,
):

    tracks = [
        await create_track(db_session, title)
        for title in [
            "Track A",
            "Track B",
            "Track C",
            "Track D",
        ]
    ]

    track_ids = [
        str(track.id)
        for track in tracks
    ]

    playlist_id = await create_playlist(
        authenticated_client,
    )

    url = f"/api/v1/playlists/{playlist_id}"

    for track_id in track_ids:

        response = await authenticated_client.post(
            f"{url}/tracks",
            json={"track_id": track_id},
        )

        assert response.status_code == 201

    # Load the playlist before modifying it.
    response = await authenticated_client.get(url)

    assert response.status_code == 200
    assert len(response.json()["entries"]) == 4

    response = await authenticated_client.delete(
        f"{url}/tracks/{track_ids[1]}"
    )

    assert response.status_code == 204

    response = await authenticated_client.get(url)

    assert response.status_code == 200

    entries = response.json()["entries"]

    assert [
        entry["track_id"]
        for entry in entries
    ] == [
        track_ids[0],
        track_ids[2],
        track_ids[3],
    ]

    assert [
        entry["position"]
        for entry in entries
    ] == [1, 2, 3]



@pytest.mark.asyncio
async def test_remove_only_track(
    authenticated_client,
    db_session,
):

    track = await create_track(db_session)
    track_id = str(track.id)

    playlist_id = await create_playlist(
        authenticated_client,
    )

    url = f"/api/v1/playlists/{playlist_id}"

    response = await authenticated_client.post(
        f"{url}/tracks",
        json={"track_id": track_id},
    )

    assert response.status_code == 201

    response = await authenticated_client.delete(
        f"{url}/tracks/{track_id}"
    )

    assert response.status_code == 204

    response = await authenticated_client.get(url)

    assert response.json()["entries"] == []

    # Adding it again should start from position 1.
    response = await authenticated_client.post(
        f"{url}/tracks",
        json={"track_id": track_id},
    )

    assert response.status_code == 201
    assert response.json()["position"] == 1




@pytest.mark.asyncio
async def test_remove_track_not_in_playlist(
    authenticated_client,
):

    playlist_id = await create_playlist(
        authenticated_client,
    )

    response = await authenticated_client.delete(
        f"/api/v1/playlists/{playlist_id}/tracks/{uuid4()}"
    )

    assert response.status_code == 404

    assert (
        response.json()["detail"]
        == "Track not found in playlist"
    )


@pytest.mark.asyncio
async def test_nonowner_cannot_remove_track(
    authenticated_client,
    admin_client,
    db_session,
):

    track = await create_track(db_session)
    track_id = str(track.id)

    playlist_id = await create_playlist(
        authenticated_client,
        is_public=True,
    )

    url = f"/api/v1/playlists/{playlist_id}"

    response = await authenticated_client.post(
        f"{url}/tracks",
        json={"track_id": track_id},
    )

    assert response.status_code == 201

    response = await admin_client.delete(
        f"{url}/tracks/{track_id}"
    )

    assert response.status_code == 404

    response = await authenticated_client.get(url)

    assert len(response.json()["entries"]) == 1


async def create_playlist_with_tracks(
    client,
    db_session,
):

    playlist_id = await create_playlist(client)

    tracks = [
        await create_track(db_session, title)
        for title in [
            "Track A",
            "Track B",
            "Track C",
        ]
    ]

    track_ids = [
        str(track.id)
        for track in tracks
    ]

    for track_id in track_ids:

        response = await client.post(
            f"/api/v1/playlists/{playlist_id}/tracks",
            json={"track_id": track_id},
        )

        assert response.status_code == 201

    return playlist_id, track_ids



@pytest.mark.asyncio
async def test_reorder_playlist_tracks(
    authenticated_client,
    db_session,
):

    playlist_id, track_ids = (
        await create_playlist_with_tracks(
            authenticated_client,
            db_session,
        )
    )

    url = f"/api/v1/playlists/{playlist_id}"

    requested_order = [
        track_ids[2],
        track_ids[0],
        track_ids[1],
    ]

    response = await authenticated_client.patch(
        f"{url}/tracks/order",
        json={"track_ids": requested_order},
    )

    assert response.status_code == 204

    response = await authenticated_client.get(url)

    assert response.status_code == 200

    entries = response.json()["entries"]

    assert [
        entry["track_id"]
        for entry in entries
    ] == requested_order

    assert [
        entry["position"]
        for entry in entries
    ] == [1, 2, 3]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change",
    ["missing", "extra", "replaced"],
)
async def test_reorder_membership_mismatch(
    authenticated_client,
    db_session,
    change,
):

    playlist_id, track_ids = (
        await create_playlist_with_tracks(
            authenticated_client,
            db_session,
        )
    )

    if change == "missing":
        requested_order = track_ids[:-1]

    elif change == "extra":
        requested_order = [
            *track_ids,
            str(uuid4()),
        ]

    else:
        requested_order = [
            *track_ids[:-1],
            str(uuid4()),
        ]

    url = f"/api/v1/playlists/{playlist_id}"

    response = await authenticated_client.patch(
        f"{url}/tracks/order",
        json={"track_ids": requested_order},
    )

    assert response.status_code == 409

    response = await authenticated_client.get(url)

    assert [
        entry["track_id"]
        for entry in response.json()["entries"]
    ] == track_ids


@pytest.mark.asyncio
async def test_reorder_duplicate_ids_rejected(
    authenticated_client,
    db_session,
):

    playlist_id, track_ids = (
        await create_playlist_with_tracks(
            authenticated_client,
            db_session,
        )
    )

    response = await authenticated_client.patch(
        f"/api/v1/playlists/{playlist_id}/tracks/order",
        json={
            "track_ids": [
                track_ids[0],
                track_ids[0],
                track_ids[2],
            ],
        },
    )

    assert response.status_code == 422



@pytest.mark.asyncio
async def test_reorder_same_order(
    authenticated_client,
    db_session,
):

    playlist_id, track_ids = (
        await create_playlist_with_tracks(
            authenticated_client,
            db_session,
        )
    )

    url = f"/api/v1/playlists/{playlist_id}"

    before = await authenticated_client.get(url)

    response = await authenticated_client.patch(
        f"{url}/tracks/order",
        json={"track_ids": track_ids},
    )

    assert response.status_code == 204

    after = await authenticated_client.get(url)

    assert (
        before.json()["updated_at"]
        == after.json()["updated_at"]
    )


@pytest.mark.asyncio
async def test_reorder_empty_playlist(
    authenticated_client,
):

    playlist_id = await create_playlist(
        authenticated_client,
    )

    response = await authenticated_client.patch(
        f"/api/v1/playlists/{playlist_id}/tracks/order",
        json={"track_ids": []},
    )

    assert response.status_code == 204


@pytest.mark.asyncio
async def test_nonowner_cannot_reorder(
    authenticated_client,
    admin_client,
    db_session,
):

    playlist_id, track_ids = (
        await create_playlist_with_tracks(
            authenticated_client,
            db_session,
        )
    )

    url = f"/api/v1/playlists/{playlist_id}"

    response = await authenticated_client.patch(
        url,
        json={"is_public": True},
    )

    assert response.status_code == 200

    response = await admin_client.patch(
        f"{url}/tracks/order",
        json={
            "track_ids": list(reversed(track_ids)),
        },
    )

    assert response.status_code == 404