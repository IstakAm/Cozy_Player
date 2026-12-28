from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Track


class TrackRepository:

    @staticmethod
    async def get_all(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Track]:

        result = await db.execute(
            select(Track)
            .options(selectinload(Track.artists))
            .order_by(Track.title)
            .offset(offset)
            .limit(limit)
        )

        return list(result.scalars().all())

    @staticmethod
    async def get_by_id(
        db: AsyncSession,
        track_id: UUID,
    ) -> Track | None:

        result = await db.execute(
            select(Track)
            .options(selectinload(Track.artists))
            .where(Track.id == track_id)
        )

        return result.scalar_one_or_none()


    @staticmethod
    async def create(
        db: AsyncSession,
        track: Track,
    ) -> Track:
        db.add(track)

        await db.flush()

        await db.refresh(
            track,
            attribute_names=["artists"],
        )

        return track