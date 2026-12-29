from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.artists.repository import ArtistRepository
from app.modules.artists.service import ArtistService


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_artist_service(
    db: DBSession,
) -> ArtistService:

    repository = ArtistRepository(db)

    return ArtistService(
        db=db,
        repository=repository,
    )