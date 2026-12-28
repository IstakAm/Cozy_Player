from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from app.db.models import Artist


class ArtistRepository:

    @staticmethod
    async def get_all(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Artist]:

        result = await db.execute(
            select(Artist)
            .order_by(Artist.name)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        artist_id,
    ) -> Artist | None:

        result = await db.execute(
            select(Artist).where(
                Artist.id == artist_id
            )
        )

        return result.scalar_one_or_none()

    @staticmethod
    async def create(
        db: AsyncSession,
        artist: Artist,
    ) -> Artist:

        db.add(artist)
        await db.flush()
        await db.refresh(artist)

        return artist


    @staticmethod
    async def get_or_create(
        db: AsyncSession,
        name: str,
    ) -> Artist:
        result = await db.execute(
            select(Artist).where(
                func.lower(Artist.name) == name.lower()
            )
        )

        artist = result.scalar_one_or_none()

        if artist is None:
            artist = Artist(name=name)
            db.add(artist)
            await db.flush()

        return artist



    