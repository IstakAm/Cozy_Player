
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Album


class AlbumRepository:
    """Handles database operations for albums."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_or_create(
        self,
        title: str,
        artist_id: UUID | None,
        release_year: int | None = None,
    ) -> Album:

        query = select(Album).where(
            func.lower(Album.title) == title.lower()
        )

        if artist_id is None:
            query = query.where(Album.artist_id.is_(None))
        else:
            query = query.where(Album.artist_id == artist_id)

        result = await self.db.execute(query)

        album = result.scalar_one_or_none()

        if album is None:
            album = Album(
                title=title,
                artist_id=artist_id,
                release_year=release_year,
            )

            self.db.add(album)
            await self.db.flush()

        return album

    async def get_all(
        self,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Album]:

        result = await self.db.execute(
            select(Album)
            .order_by(Album.title)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    async def get_by_id(
        self,
        album_id: UUID,
    ) -> Album | None:

        result = await self.db.execute(
            select(Album).where(
                Album.id == album_id
            )
        )

        return result.scalar_one_or_none()

    async def create(
        self,
        album: Album,
    ) -> Album:

        self.db.add(album)

        await self.db.flush()
        await self.db.refresh(album)

        return album
