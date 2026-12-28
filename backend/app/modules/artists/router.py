from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.artists.service import ArtistService
from app.schemas.artist import ArtistCreate, ArtistResponse


router = APIRouter(
    prefix="/artists",
    tags=["Artists"],
)


DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "",
    response_model=list[ArtistResponse],
)
async def list_artists(
    db: DBSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    return await ArtistService.get_artists(
        db,
        offset,
        limit,
    )


@router.post(
    "",
    response_model=ArtistResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_artist(
    data: ArtistCreate,
    db: DBSession,
):
    return await ArtistService.create_artist(db, data)