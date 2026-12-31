from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.modules.tracks.repository import TrackRepository
from app.db.session import get_db
from app.modules.playlists.repository import (
    PlaylistRepository,
)
from app.modules.playlists.service import (
    PlaylistService,
)


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_playlist_service(
    db: DBSession,
) -> PlaylistService:

    return PlaylistService(
        db=db,
        repository=PlaylistRepository(db),
        track_repository=TrackRepository(db),
    )