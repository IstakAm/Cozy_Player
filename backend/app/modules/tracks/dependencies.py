from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.infrastructure.storage import object_storage
from app.modules.artists.repository import ArtistRepository
from app.modules.albums.repository import AlbumRepository
from app.modules.tracks.repository import TrackRepository
from app.modules.tracks.service import TrackService


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_track_service(
    db: DBSession,
) -> TrackService:

    return TrackService(
        db=db,
        track_repository=TrackRepository(db),
        artist_repository=ArtistRepository(db),
        album_repository=AlbumRepository(db),
        storage=object_storage,
    )