from uuid import uuid4

import pytest
import pytest_asyncio

from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    User,
    Playlist,
    PlaylistTrack,
    Track,
)


@pytest_asyncio.fixture
async def playlist_data(db_session):
    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Database constraint tests require PostgreSQL"
        )

    users = [
        User(
            email=f"{uuid4().hex}@example.com",
            hashed_password="test-hash",
            display_name=f"User {index}",
            is_active=True,
        )
        for index in range(2)
    ]

    db_session.add_all(users)
    await db_session.flush()

    playlists = [
        Playlist(
            user_id=users[0].id,
            name="First Playlist",
            is_public=False,
        ),
        Playlist(
            user_id=users[1].id,
            name="Second Playlist",
            is_public=True,
        ),
    ]

    tracks = [
        Track(
            title=f"Track {index}",
            duration_ms=1000,
            original_filename=f"{uuid4()}.mp3",
            storage_object_key=f"test/{uuid4()}.mp3",
            mime_type="audio/mpeg",
            file_size=100,
        )
        for index in range(3)
    ]

    db_session.add_all(playlists)
    db_session.add_all(tracks)

    await db_session.flush()

    db_session.add_all([
        PlaylistTrack(
            playlist_id=playlists[0].id,
            track_id=tracks[0].id,
            position=1,
        ),
        PlaylistTrack(
            playlist_id=playlists[0].id,
            track_id=tracks[1].id,
            position=2,
        ),
        PlaylistTrack(
            playlist_id=playlists[1].id,
            track_id=tracks[0].id,
            position=1,
        ),
    ])

    await db_session.commit()

    return {
        "users": [user.id for user in users],
        "playlists": [playlist.id for playlist in playlists],
        "tracks": [track.id for track in tracks],
    }


async def assert_integrity_violation(
    db,
    statement,
    expected_sqlstate: str,
):
    with pytest.raises(IntegrityError) as exc:
        await db.execute(statement)

    await db.rollback()

    assert exc.value.orig.sqlstate == expected_sqlstate



@pytest.mark.asyncio
async def test_duplicate_track_constraint(
    db_session,
    playlist_data,
):
    statement = insert(PlaylistTrack).values(
        playlist_id=playlist_data["playlists"][0],
        track_id=playlist_data["tracks"][0],
        position=3,
    )

    await assert_integrity_violation(
        db_session,
        statement,
        expected_sqlstate="23505",
    )


@pytest.mark.asyncio
async def test_duplicate_position_constraint(
    db_session,
    playlist_data,
):
    statement = insert(PlaylistTrack).values(
        playlist_id=playlist_data["playlists"][0],
        track_id=playlist_data["tracks"][2],
        position=1,
    )

    await assert_integrity_violation(
        db_session,
        statement,
        expected_sqlstate="23505",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("position", [0, -1, -100])
async def test_positive_position_constraint(
    db_session,
    playlist_data,
    position,
):
    statement = insert(PlaylistTrack).values(
        playlist_id=playlist_data["playlists"][0],
        track_id=playlist_data["tracks"][2],
        position=position,
    )

    await assert_integrity_violation(
        db_session,
        statement,
        expected_sqlstate="23514",
    )

@pytest.mark.asyncio
async def test_playlist_track_foreign_key(
    db_session,
    playlist_data,
):
    statement = insert(PlaylistTrack).values(
        playlist_id=playlist_data["playlists"][0],
        track_id=uuid4(),
        position=3,
    )

    await assert_integrity_violation(
        db_session,
        statement,
        expected_sqlstate="23503",
    )

@pytest.mark.asyncio
async def test_playlist_foreign_key(
    db_session,
    playlist_data,
):
    statement = insert(PlaylistTrack).values(
        playlist_id=uuid4(),
        track_id=playlist_data["tracks"][0],
        position=1,
    )

    await assert_integrity_violation(
        db_session,
        statement,
        expected_sqlstate="23503",
    )


@pytest.mark.asyncio
async def test_playlist_delete_cascade(
    db_session,
    playlist_data,
):
    playlist_id = playlist_data["playlists"][0]
    other_playlist_id = playlist_data["playlists"][1]

    await db_session.execute(
        delete(Playlist).where(
            Playlist.id == playlist_id
        )
    )

    await db_session.commit()

    result = await db_session.execute(
        select(PlaylistTrack).where(
            PlaylistTrack.playlist_id == playlist_id
        )
    )

    assert result.scalars().all() == []

    result = await db_session.execute(
        select(PlaylistTrack).where(
            PlaylistTrack.playlist_id == other_playlist_id
        )
    )

    assert len(result.scalars().all()) == 1

    result = await db_session.execute(
        select(Track.id)
    )

    assert set(result.scalars().all()) == set(
        playlist_data["tracks"]
    )


@pytest.mark.asyncio
async def test_track_delete_cascade(
    db_session,
    playlist_data,
):
    track_id = playlist_data["tracks"][0]

    await db_session.execute(
        delete(Track).where(
            Track.id == track_id
        )
    )

    await db_session.commit()

    result = await db_session.execute(
        select(PlaylistTrack.track_id)
    )

    assert result.scalars().all() == [
        playlist_data["tracks"][1]
    ]

    result = await db_session.execute(
        select(Playlist.id)
    )

    assert set(result.scalars().all()) == set(
        playlist_data["playlists"]
    )


@pytest.mark.asyncio
async def test_user_delete_cascade(
    db_session,
    playlist_data,
):
    user_id = playlist_data["users"][0]
    other_playlist_id = playlist_data["playlists"][1]

    await db_session.execute(
        delete(User).where(
            User.id == user_id
        )
    )

    await db_session.commit()

    result = await db_session.execute(
        select(Playlist.id)
    )

    assert result.scalars().all() == [
        other_playlist_id
    ]

    result = await db_session.execute(
        select(PlaylistTrack.playlist_id)
    )

    assert result.scalars().all() == [
        other_playlist_id
    ]

    result = await db_session.execute(
        select(Track.id)
    )

    assert set(result.scalars().all()) == set(
        playlist_data["tracks"]
    )