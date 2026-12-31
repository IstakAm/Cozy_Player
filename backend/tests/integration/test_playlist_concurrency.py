import asyncio
from uuid import uuid4

import pytest
import pytest_asyncio

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
)

from app.db.models import (
    User,
    Playlist,
    PlaylistTrack,
    Track,
)

from app.modules.playlists.repository import PlaylistRepository
from app.modules.playlists.service import PlaylistService
from app.modules.tracks.repository import TrackRepository

from app.modules.playlists.exceptions import (
    TrackAlreadyInPlaylistError,
    PlaylistOrderMismatchError,
)

from app.schemas.playlist import (
    PlaylistTrackAdd,
    PlaylistReorder,
)


@pytest_asyncio.fixture
async def session_factory(db_session):
    if db_session.get_bind().dialect.name != "postgresql":
        pytest.skip(
            "Playlist concurrency tests require PostgreSQL"
        )

    return async_sessionmaker(
        bind=db_session.bind,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


def make_service(db: AsyncSession) -> PlaylistService:
    return PlaylistService(
        db=db,
        repository=PlaylistRepository(db),
        track_repository=TrackRepository(db),
    )



async def seed_playlist(
    db: AsyncSession,
    initial_count: int = 0,
):
    user = User(
        email=f"{uuid4().hex}@example.com",
        hashed_password="test-hash",
        display_name="Test User",
        is_active=True,
    )

    db.add(user)
    await db.flush()

    playlist = Playlist(
        user_id=user.id,
        name="Concurrency Test",
        is_public=False,
    )

    tracks = []

    for index in range(3):
        object_id = uuid4()

        track = Track(
            title=f"Track {index + 1}",
            duration_ms=1000,
            original_filename=f"{object_id}.mp3",
            storage_object_key=f"test/{object_id}.mp3",
            mime_type="audio/mpeg",
            file_size=100,
        )

        tracks.append(track)

    db.add(playlist)
    db.add_all(tracks)

    await db.flush()

    track_ids = [track.id for track in tracks]

    for position, track_id in enumerate(
        track_ids[:initial_count],
        start=1,
    ):
        db.add(
            PlaylistTrack(
                playlist_id=playlist.id,
                track_id=track_id,
                position=position,
            )
        )

    await db.commit()

    return user.id, playlist.id, track_ids


async def wait_until_blocked(
    observer: AsyncSession,
    blocking_pid: int,
    waiting_pid: int,
) -> None:

    async with asyncio.timeout(10):
        while True:
            result = await observer.execute(
                text(
                    """
                    SELECT CAST(:blocking_pid AS integer)
                    = ANY(
                        pg_blocking_pids(
                            CAST(:waiting_pid AS integer)
                        )
                    )
                    """
                ),
                {
                    "blocking_pid": blocking_pid,
                    "waiting_pid": waiting_pid,
                },
            )

            if result.scalar_one():
                return

            await asyncio.sleep(0.02)


async def run_blocked_mutations(
    observer,
    session_factory,
    user_id,
    playlist_id,
    first_operation,
    second_operation,
):
    async with (
        session_factory() as first_db,
        session_factory() as second_db,
    ):
        first_pid = await first_db.scalar(
            text("SELECT pg_backend_pid()")
        )

        second_pid = await second_db.scalar(
            text("SELECT pg_backend_pid()")
        )

        assert first_pid != second_pid

        first_service = make_service(first_db)
        second_service = make_service(second_db)

        repository = PlaylistRepository(first_db)

        playlist = await repository.get_owned_for_update(
            playlist_id=playlist_id,
            user_id=user_id,
        )

        assert playlist is not None

        waiting_task = asyncio.create_task(
            second_operation(second_service)
        )

        try:
            await wait_until_blocked(
                observer,
                first_pid,
                second_pid,
            )

            await first_operation(first_service)

            return await asyncio.wait_for(
                waiting_task,
                timeout=10,
            )

        finally:
            if not waiting_task.done():
                waiting_task.cancel()

            await asyncio.gather(
                waiting_task,
                return_exceptions=True,
            )


async def assert_order(
    db: AsyncSession,
    playlist_id,
    expected_track_ids,
):
    result = await db.execute(
        select(
            PlaylistTrack.track_id,
            PlaylistTrack.position,
        )
        .where(
            PlaylistTrack.playlist_id == playlist_id
        )
        .order_by(PlaylistTrack.position)
    )

    actual = [
        tuple(row)
        for row in result.all()
    ]

    expected = [
        (track_id, position)
        for position, track_id in enumerate(
            expected_track_ids,
            start=1,
        )
    ]

    assert actual == expected



@pytest.mark.asyncio
async def test_concurrent_append(
    db_session,
    session_factory,
):
    user_id, playlist_id, tracks = await seed_playlist(
        db_session
    )

    async def first_operation(service):
        return await service.add_track(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistTrackAdd(track_id=tracks[0]),
        )

    async def second_operation(service):
        return await service.add_track(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistTrackAdd(track_id=tracks[1]),
        )

    await run_blocked_mutations(
        db_session,
        session_factory,
        user_id,
        playlist_id,
        first_operation,
        second_operation,
    )

    await assert_order(
        db_session,
        playlist_id,
        [tracks[0], tracks[1]],
    )


@pytest.mark.asyncio
async def test_concurrent_duplicate_append(
    db_session,
    session_factory,
):
    user_id, playlist_id, tracks = await seed_playlist(
        db_session
    )

    async def operation(service):
        return await service.add_track(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistTrackAdd(track_id=tracks[0]),
        )

    with pytest.raises(TrackAlreadyInPlaylistError):
        await run_blocked_mutations(
            db_session,
            session_factory,
            user_id,
            playlist_id,
            operation,
            operation,
        )

    await assert_order(
        db_session,
        playlist_id,
        [tracks[0]],
    )



@pytest.mark.asyncio
async def test_concurrent_append_and_stale_reorder(
    db_session,
    session_factory,
):
    user_id, playlist_id, tracks = await seed_playlist(
        db_session,
        initial_count=2,
    )

    async def first_operation(service):
        return await service.add_track(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistTrackAdd(track_id=tracks[2]),
        )

    async def second_operation(service):
        return await service.reorder_tracks(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistReorder(
                track_ids=[tracks[1], tracks[0]]
            ),
        )

    with pytest.raises(PlaylistOrderMismatchError):
        await run_blocked_mutations(
            db_session,
            session_factory,
            user_id,
            playlist_id,
            first_operation,
            second_operation,
        )

    await assert_order(
        db_session,
        playlist_id,
        tracks,
    )



@pytest.mark.asyncio
async def test_concurrent_remove_and_append(
    db_session,
    session_factory,
):
    user_id, playlist_id, tracks = await seed_playlist(
        db_session,
        initial_count=2,
    )

    async def first_operation(service):
        return await service.remove_track(
            playlist_id=playlist_id,
            user_id=user_id,
            track_id=tracks[0],
        )

    async def second_operation(service):
        return await service.add_track(
            playlist_id=playlist_id,
            user_id=user_id,
            data=PlaylistTrackAdd(track_id=tracks[2]),
        )

    await run_blocked_mutations(
        db_session,
        session_factory,
        user_id,
        playlist_id,
        first_operation,
        second_operation,
    )

    await assert_order(
        db_session,
        playlist_id,
        [tracks[1], tracks[2]],
    )