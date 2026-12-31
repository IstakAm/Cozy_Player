from uuid import uuid4

import pytest

from app.db.models import (
    Artist,
    Playlist,
    PlaylistTrack,
    Track,
    User,
)

from app.modules.playlists.repository import (
    PlaylistRepository,
)

from app.schemas.playlist import (
    PlaylistDetailResponse,
)


async def create_user(db):

    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-hash",
        display_name="Test User",
    )

    db.add(user)
    await db.flush()

    return user



@pytest.mark.asyncio
async def test_create_playlist(db_session):

    user = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    playlist = await repository.create(
        Playlist(
            user_id=user.id,
            name="Rock Music",
        )
    )

    await db_session.commit()

    assert playlist.id is not None
    assert playlist.user_id == user.id
    assert playlist.name == "Rock Music"
    assert playlist.is_public is False


@pytest.mark.asyncio
async def test_list_owned_playlists(db_session):

    first_user = await create_user(db_session)
    second_user = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    first_playlist = await repository.create(
        Playlist(
            user_id=first_user.id,
            name="My Playlist",
        )
    )

    await repository.create(
        Playlist(
            user_id=second_user.id,
            name="Someone Else's Public Playlist",
            is_public=True,
        )
    )

    await db_session.commit()

    playlists = await repository.get_owned(
        user_id=first_user.id,
    )

    assert len(playlists) == 1
    assert playlists[0].id == first_playlist.id


@pytest.mark.asyncio
async def test_playlist_visibility(db_session):

    owner = await create_user(db_session)
    other_user = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    private = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Private Playlist",
        )
    )

    public = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Public Playlist",
            is_public=True,
        )
    )

    await db_session.commit()

    assert await repository.get_visible_detail(
        private.id,
        owner.id,
    ) is not None

    assert await repository.get_visible_detail(
        private.id,
        other_user.id,
    ) is None

    assert await repository.get_visible_detail(
        public.id,
        other_user.id,
    ) is not None


@pytest.mark.asyncio
async def test_playlist_update_requires_owner(
    db_session,
):

    owner = await create_user(db_session)
    other_user = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    playlist = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Public Playlist",
            is_public=True,
        )
    )

    await db_session.commit()

    assert await repository.get_owned_for_update(
        playlist.id,
        other_user.id,
    ) is None

    assert await repository.get_owned_for_update(
        playlist.id,
        owner.id,
    ) is not None

    await db_session.rollback()



@pytest.mark.asyncio
async def test_update_playlist(db_session):

    owner = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    playlist = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Old Name",
        )
    )

    await db_session.commit()

    playlist = await repository.get_owned_for_update(
        playlist.id,
        owner.id,
    )

    assert playlist is not None

    playlist.name = "New Name"
    playlist.is_public = True

    playlist = await repository.save(playlist)

    await db_session.commit()

    assert playlist.name == "New Name"
    assert playlist.is_public is True


@pytest.mark.asyncio
async def test_playlist_detail_loads_tracks_and_artists(
    db_session,
):

    owner = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    playlist = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Test Playlist",
        )
    )

    artist = Artist(name="Test Artist")

    first_track = Track(
        title="First Track",
        duration_ms=1000,
        original_filename="first.mp3",
        storage_object_key="audio/first.mp3",
        mime_type="audio/mpeg",
        file_size=100,
        artists=[artist],
    )

    second_track = Track(
        title="Second Track",
        duration_ms=2000,
        original_filename="second.mp3",
        storage_object_key="audio/second.mp3",
        mime_type="audio/mpeg",
        file_size=200,
        artists=[artist],
    )

    db_session.add_all([
        first_track,
        second_track,
    ])

    await db_session.flush()

    # Insert entries in reverse order deliberately.
    db_session.add_all([
        PlaylistTrack(
            playlist_id=playlist.id,
            track_id=second_track.id,
            position=2,
        ),
        PlaylistTrack(
            playlist_id=playlist.id,
            track_id=first_track.id,
            position=1,
        ),
    ])

    playlist_id = playlist.id
    owner_id = owner.id

    await db_session.commit()

    # Remove existing ORM objects so the repository
    # must actually load their relationships again.
    db_session.expunge_all()

    loaded = await repository.get_visible_detail(
        playlist_id,
        owner_id,
    )

    assert loaded is not None

    response = PlaylistDetailResponse.model_validate(
        loaded,
    )

    assert len(response.entries) == 2

    assert response.entries[0].position == 1
    assert response.entries[0].track.title == "First Track"

    assert response.entries[1].position == 2
    assert response.entries[1].track.title == "Second Track"

    assert (
        response.entries[0].track.artists[0].name
        == "Test Artist"
    )



@pytest.mark.asyncio
async def test_delete_playlist(db_session):

    owner = await create_user(db_session)

    repository = PlaylistRepository(db_session)

    playlist = await repository.create(
        Playlist(
            user_id=owner.id,
            name="Delete Me",
        )
    )

    playlist_id = playlist.id
    owner_id = owner.id

    await db_session.commit()

    await repository.delete(playlist)
    await db_session.commit()

    assert await repository.get_visible_detail(
        playlist_id,
        owner_id,
    ) is None


