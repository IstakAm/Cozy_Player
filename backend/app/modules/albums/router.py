from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.albums.service import AlbumService
from app.schemas.album import AlbumCreate, AlbumResponse


router = APIRouter(
    prefix="/albums",
    tags=["Albums"],
)


DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "",
    response_model=list[AlbumResponse],
)
async def list_albums(
    db: DBSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    return await AlbumService.get_albums(
        db,
        offset,
        limit,
    )


@router.post(
    "",
    response_model=AlbumResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_album(
    data: AlbumCreate,
    db: DBSession,
):
    return await AlbumService.create_album(db, data)