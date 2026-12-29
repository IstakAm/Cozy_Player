
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Album
from app.modules.albums.repository import AlbumRepository
from app.schemas.album import AlbumCreate


class AlbumService:
    """Handles album-related business logic."""

    def __init__(
        self,
        db: AsyncSession,
        repository: AlbumRepository,
    ):
        self.db = db
        self.repository = repository

    async def get_albums(
        self,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Album]:

        return await self.repository.get_all(
            offset=offset,
            limit=limit,
        )

    async def create_album(
        self,
        data: AlbumCreate,
    ) -> Album:

        album = Album(
            title=data.title,
            release_year=data.release_year,
            artist_id=data.artist_id,
        )

        try:
            album = await self.repository.create(album)

            await self.db.commit()
            await self.db.refresh(album)

            return album

        except Exception:
            await self.db.rollback()
            raise
