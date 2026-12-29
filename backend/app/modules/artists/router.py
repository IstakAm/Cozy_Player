from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi_utils.cbv import cbv

from app.modules.artists.dependencies import get_artist_service
from app.modules.artists.service import ArtistService
from app.schemas.artist import ArtistCreate, ArtistResponse


router = APIRouter(
    tags=["Artists"],
)


@cbv(router)
class ArtistView:

    service: ArtistService = Depends(get_artist_service)

    @router.get(
        "/artists",
        response_model=list[ArtistResponse],
    )
    async def list_artists(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ):
        return await self.service.get_artists(
            offset=offset,
            limit=limit,
        )

    @router.post(
        "/artists",
        response_model=ArtistResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_artist(
        self,
        data: ArtistCreate,
    ):
        return await self.service.create_artist(data)