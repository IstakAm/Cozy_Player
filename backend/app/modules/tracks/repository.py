
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Track


class TrackRepository:
    """Handles database operations for tracks."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_all(
        self,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Track]:

        result = await self.db.execute(
            select(Track)
            .options(selectinload(Track.artists))
            .order_by(Track.title)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    async def get_by_id(
        self,
        track_id: UUID,
    ) -> Track | None:

        result = await self.db.execute(
            select(Track)
            .options(selectinload(Track.artists))
            .where(Track.id == track_id)
        )

        return result.scalar_one_or_none()

    async def create(
        self,
        track: Track,
    ) -> Track:

        self.db.add(track)

        await self.db.flush()

        await self.db.refresh(
            track,
            attribute_names=["artists"],
        )

        return track
