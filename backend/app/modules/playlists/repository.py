from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import (
    Playlist,
    PlaylistTrack,
    Track,
)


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