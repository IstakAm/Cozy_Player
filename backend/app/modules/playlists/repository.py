from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import func
from app.db.models import (
    Playlist,
    PlaylistTrack,
    Track,
)

from sqlalchemy import case

from sqlalchemy import delete, update
class PlaylistRepository:
    """Handles database operations for playlists."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        playlist: Playlist,
    ) -> Playlist:

        self.db.add(playlist)

        await self.db.flush()
        await self.db.refresh(playlist)

        return playlist

    async def get_owned(
        self,
        user_id: UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Playlist]:

        statement = (
            select(Playlist)
            .where(
                Playlist.user_id == user_id,
            )
            .order_by(
                Playlist.created_at.desc(),
                Playlist.id,
            )
            .offset(offset)
            .limit(limit)
        )

        result = await self.db.execute(statement)

        return list(result.scalars().all())

    async def get_visible_detail(
        self,
        playlist_id: UUID,
        user_id: UUID,
    ) -> Playlist | None:

        statement = (
            select(Playlist)
            .where(
                Playlist.id == playlist_id,
                or_(
                    Playlist.user_id == user_id,
                    Playlist.is_public.is_(True),
                ),
            )
            .options(
                selectinload(Playlist.entries)
                .joinedload(PlaylistTrack.track)
                .selectinload(Track.artists)
            )
            .execution_options(
                populate_existing=True,
            )
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none()

    async def get_owned_for_update(
        self,
        playlist_id: UUID,
        user_id: UUID,
    ) -> Playlist | None:

        statement = (
            select(Playlist)
            .where(
                Playlist.id == playlist_id,
                Playlist.user_id == user_id,
            )
            .with_for_update()
            .execution_options(
                populate_existing=True,
            )
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none()

    async def save(
        self,
        playlist: Playlist,
    ) -> Playlist:

        await self.db.flush()
        await self.db.refresh(playlist)

        return playlist

    async def delete(
        self,
        playlist: Playlist,
    ) -> None:

        await self.db.delete(playlist)
        await self.db.flush()


    async def has_track(
    self,
    playlist_id: UUID,
    track_id: UUID,
    ) -> bool:

        statement = select(
            select(PlaylistTrack.playlist_id)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
                PlaylistTrack.track_id == track_id,
            )
            .exists()
        )

        result = await self.db.execute(statement)

        return result.scalar_one()




    async def get_next_position(
    self,
    playlist_id: UUID,
    ) -> int:

        statement = select(
            func.coalesce(
                func.max(PlaylistTrack.position),
                0,
            ) + 1
        ).where(
            PlaylistTrack.playlist_id == playlist_id
        )

        result = await self.db.execute(statement)

        return result.scalar_one()



    async def create_entry(
    self,
    entry: PlaylistTrack,
    ) -> PlaylistTrack:

        self.db.add(entry)

        await self.db.flush()

        await self.db.refresh(
            entry,
            attribute_names=["added_at"],
        )

        return entry




    async def delete_entry(
    self,
    playlist_id: UUID,
    track_id: UUID,
    ) -> int | None:

        statement = (
            delete(PlaylistTrack)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
                PlaylistTrack.track_id == track_id,
            )
            .returning(PlaylistTrack.position)
        )

        result = await self.db.execute(statement)

        return result.scalar_one_or_none()




    async def compact_positions(
    self,
    playlist_id: UUID,
    removed_position: int,
    ) -> None:

        result = await self.db.execute(
            select(func.max(PlaylistTrack.position))
            .where(
                PlaylistTrack.playlist_id == playlist_id,
            )
        )

        max_position = result.scalar_one()

        if (
            max_position is None
            or max_position < removed_position
        ):
            return

        # Phase 1: Move affected entries above the
        # current maximum position.
        temporary_update = (
            update(PlaylistTrack)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
                PlaylistTrack.position > removed_position,
            )
            .values(
                position=(
                    PlaylistTrack.position
                    + max_position
                ),
            )
            .execution_options(
                synchronize_session=False,
            )
        )

        await self.db.execute(temporary_update)

        # Phase 2: Move temporary entries into their
        # final positions.
        final_update = (
            update(PlaylistTrack)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
                PlaylistTrack.position > max_position,
            )
            .values(
                position=(
                    PlaylistTrack.position
                    - max_position
                    - 1
                ),
            )
            .execution_options(
                synchronize_session=False,
            )
        )

        await self.db.execute(final_update)


    async def get_ordered_track_ids(
    self,
    playlist_id: UUID,
    ) -> list[UUID]:

        statement = (
            select(PlaylistTrack.track_id)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
            )
            .order_by(PlaylistTrack.position)
        )

        result = await self.db.execute(statement)

        return list(result.scalars().all())



    async def reorder_entries(
    self,
    playlist_id: UUID,
    track_ids: list[UUID],
    ) -> None:

        if not track_ids:
            return

        result = await self.db.execute(
            select(func.max(PlaylistTrack.position))
            .where(
                PlaylistTrack.playlist_id == playlist_id,
            )
        )

        max_position = result.scalar_one()

        if max_position is None:
            raise RuntimeError(
                "Cannot reorder missing playlist entries"
            )

        # Phase 1: Free all original positions.
        temporary_update = (
            update(PlaylistTrack)
            .where(
                PlaylistTrack.playlist_id == playlist_id,
            )
            .values(
                position=(
                    PlaylistTrack.position
                    + max_position
                ),
            )
            .execution_options(
                synchronize_session=False,
            )
        )

        await self.db.execute(temporary_update)

        # Map each track ID to its desired position.
        positions = {
            track_id: position
            for position, track_id in enumerate(
                track_ids,
                start=1,
            )
        }

        # Process large mappings in bounded batches.
        batch_size = 250

        for offset in range(
            0,
            len(track_ids),
            batch_size,
        ):

            batch_ids = track_ids[
                offset:offset + batch_size
            ]

            batch_positions = {
                track_id: positions[track_id]
                for track_id in batch_ids
            }

            final_update = (
                update(PlaylistTrack)
                .where(
                    PlaylistTrack.playlist_id == playlist_id,
                    PlaylistTrack.track_id.in_(batch_ids),
                )
                .values(
                    position=case(
                        batch_positions,
                        value=PlaylistTrack.track_id,
                        else_=PlaylistTrack.position,
                    ),
                )
                .execution_options(
                    synchronize_session=False,
                )
            )

            await self.db.execute(final_update)