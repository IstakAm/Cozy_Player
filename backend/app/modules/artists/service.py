from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Artist
from app.modules.artists.repository import ArtistRepository
from app.schemas.artist import ArtistCreate


class ArtistService:

    @staticmethod
    async def get_artists(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ):
        return await ArtistRepository.get_all(
            db,
            offset,
            limit,
        )

    @staticmethod
    async def create_artist(
        db: AsyncSession,
        data: ArtistCreate,
    ) -> Artist:

        artist = Artist(
            name=data.name,
            sort_name=data.sort_name,
            biography=data.biography,
        )

        try:
            artist = await ArtistRepository.create(db, artist)
            await db.commit()
            await db.refresh(artist)

            return artist

        except Exception:
            await db.rollback()
            raise