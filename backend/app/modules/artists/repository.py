
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Artist


class ArtistRepository:
    """Handles database operations for artists."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all(
        self,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Artist]:

        result = await self.db.execute(
            select(Artist)
            .order_by(Artist.name)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    async def get_by_id(
        self,
        artist_id: UUID,
    ) -> Artist | None:

        result = await self.db.execute(
            select(Artist).where(
                Artist.id == artist_id
            )
        )

        return result.scalar_one_or_none()

    async def create(
        self,
        artist: Artist,
    ) -> Artist:

        self.db.add(artist)

        await self.db.flush()
        await self.db.refresh(artist)

        return artist

    async def get_or_create(
        self,
        name: str,
    ) -> Artist:

        result = await self.db.execute(
            select(Artist).where(
                func.lower(Artist.name) == name.lower()
            )
        )

        artist = result.scalar_one_or_none()

        if artist is None:
            artist = Artist(name=name)

            self.db.add(artist)
            await self.db.flush()

        return artist
