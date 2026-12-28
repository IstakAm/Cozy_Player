from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Album
from sqlalchemy import func, select




class AlbumRepository:



    @staticmethod
    async def get_or_create(
        db: AsyncSession,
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

        result = await db.execute(query)

        album = result.scalar_one_or_none()

        if album is None:
            album = Album(
                title=title,
                artist_id=artist_id,
                release_year=release_year,
            )

            db.add(album)
            await db.flush()

        return album



    @staticmethod
    async def get_all(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Album]:

        result = await db.execute(
            select(Album)
            .order_by(Album.title)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        album_id: UUID,
    ) -> Album | None:

        result = await db.execute(
            select(Album).where(
                Album.id == album_id
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def create(
        db: AsyncSession,
        album: Album,
    ) -> Album:

        db.add(album)
        await db.flush()
        await db.refresh(album)

        return album