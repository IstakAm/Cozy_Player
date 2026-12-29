from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.infrastructure.storage import object_storage
from app.modules.streaming.service import StreamingService
from app.modules.tracks.repository import TrackRepository


DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_streaming_service(
    db: DBSession,
) -> StreamingService:

    return StreamingService(
        repository=TrackRepository(db),
        storage=object_storage,
    )