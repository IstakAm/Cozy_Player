from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Album
from app.modules.albums.repository import AlbumRepository
from app.schemas.album import AlbumCreate


class AlbumService:

    @staticmethod
    async def get_albums(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ):
        return await AlbumRepository.get_all(
            db,
            offset,
            limit,
        )

    @staticmethod
    async def create_album(
        db: AsyncSession,
        data: AlbumCreate,
    ) -> Album:

        album = Album(
            title=data.title,
            release_year=data.release_year,
            artist_id=data.artist_id,
        )

        try:
            album = await AlbumRepository.create(db, album)
            await db.commit()
            await db.refresh(album)

            return album

        except Exception:
            await db.rollback()
            raise