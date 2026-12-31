
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi_utils.cbv import cbv

from app.modules.albums.dependencies import get_album_service
from app.modules.albums.service import AlbumService
from app.schemas.album import AlbumCreate, AlbumResponse
from app.modules.auth.dependencies import (
    get_current_user,
    get_current_admin,
)

router = APIRouter(
    tags=["Albums"],
)


@cbv(router)
class AlbumView:
    service: AlbumService = Depends(get_album_service)


    @router.get(
        "/albums",
        response_model=list[AlbumResponse],
        dependencies=[Depends(get_current_user)],
    )
    async def list_albums(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ):
        return await self.service.get_albums(
            offset=offset,
            limit=limit,
        )

    @router.post(
        "/albums",
        response_model=AlbumResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[Depends(get_current_admin)],
    )
    async def create_album(
        self,
        data: AlbumCreate,
    ):
        return await self.service.create_album(data)
