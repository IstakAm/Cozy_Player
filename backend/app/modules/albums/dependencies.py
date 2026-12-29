
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.albums.repository import AlbumRepository
from app.modules.albums.service import AlbumService


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_album_service(
    db: DBSession,
) -> AlbumService:

    repository = AlbumRepository(db)

    return AlbumService(
        db=db,
        repository=repository,
    )
