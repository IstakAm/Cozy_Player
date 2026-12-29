
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Artist
from app.modules.artists.repository import ArtistRepository
from app.schemas.artist import ArtistCreate


class ArtistService:

    def __init__(
        self,
        db: AsyncSession,
        repository: ArtistRepository,
    ):
        self.db = db
        self.repository = repository

    async def get_artists(
        self,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Artist]:

        return await self.repository.get_all(
            offset,
            limit,
        )

    async def create_artist(
        self,
        data: ArtistCreate,
    ) -> Artist:

        artist = Artist(
            name=data.name,
            sort_name=data.sort_name,
            biography=data.biography,
        )

        try:
            artist = await self.repository.create(artist)

            await self.db.commit()
            await self.db.refresh(artist)

            return artist

        except Exception:
            await self.db.rollback()
            raise
