from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    status,
)

from fastapi_utils.cbv import cbv

from app.modules.auth.dependencies import (
    get_current_user,
)

from app.modules.playlists.dependencies import (
    get_playlist_service,
)
from app.modules.playlists.exceptions import (
    PlaylistNotFoundError,
)
from app.modules.playlists.service import (
    PlaylistService,
)

from app.schemas.auth import AuthenticatedUser

from app.schemas.playlist import (
    PlaylistCreate,
    PlaylistUpdate,
    PlaylistResponse,
    PlaylistDetailResponse,
)

from app.modules.playlists.exceptions import (
    TrackAlreadyInPlaylistError,
    TrackNotFoundError,
)

from app.schemas.playlist import (
    PlaylistTrackAdd,
    PlaylistTrackResponse,
)


from app.modules.playlists.exceptions import (
    TrackNotInPlaylistError,
)

from app.modules.playlists.exceptions import (
    PlaylistOrderMismatchError,
)

from app.schemas.playlist import PlaylistReorder

router = APIRouter(
    tags=["Playlists"],
)


@cbv(router)
class PlaylistView:

    service: PlaylistService = Depends(
        get_playlist_service,
    )

    current_user: AuthenticatedUser = Depends(
        get_current_user,
    )

    @router.post(
        "/playlists",
        response_model=PlaylistResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_playlist(
        self,
        data: PlaylistCreate,
    ):

        return await self.service.create_playlist(
            user_id=self.current_user.id,
            data=data,
        )

    @router.get(
        "/playlists",
        response_model=list[PlaylistResponse],
    )
    async def list_playlists(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ):

        return await self.service.get_playlists(
            user_id=self.current_user.id,
            offset=offset,
            limit=limit,
        )

    @router.get(
        "/playlists/{playlist_id}",
        response_model=PlaylistDetailResponse,
    )
    async def get_playlist(
        self,
        playlist_id: UUID,
    ):

        try:
            return await self.service.get_playlist(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

    @router.patch(
        "/playlists/{playlist_id}",
        response_model=PlaylistResponse,
    )
    async def update_playlist(
        self,
        playlist_id: UUID,
        data: PlaylistUpdate,
    ):

        try:
            return await self.service.update_playlist(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
                data=data,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

    @router.delete(
        "/playlists/{playlist_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
    )
    async def delete_playlist(
        self,
        playlist_id: UUID,
    ):

        try:
            await self.service.delete_playlist(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

        return Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )




    @router.post(
    "/playlists/{playlist_id}/tracks",
    response_model=PlaylistTrackResponse,
    status_code=status.HTTP_201_CREATED,
    )
    async def add_track(
        self,
        playlist_id: UUID,
        data: PlaylistTrackAdd,
    ):

        try:
            return await self.service.add_track(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
                data=data,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

        except TrackNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Track not found",
            ) from exc

        except TrackAlreadyInPlaylistError as exc:
            raise HTTPException(
                status_code=409,
                detail="Track already exists in playlist",
            ) from exc



    @router.delete(
    "/playlists/{playlist_id}/tracks/{track_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    )
    async def remove_track(
        self,
        playlist_id: UUID,
        track_id: UUID,
    ):

        try:
            await self.service.remove_track(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
                track_id=track_id,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

        except TrackNotInPlaylistError as exc:
            raise HTTPException(
                status_code=404,
                detail="Track not found in playlist",
            ) from exc

        return Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )



    @router.patch(
    "/playlists/{playlist_id}/tracks/order",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    )
    async def reorder_tracks(
        self,
        playlist_id: UUID,
        data: PlaylistReorder,
    ):

        try:
            await self.service.reorder_tracks(
                playlist_id=playlist_id,
                user_id=self.current_user.id,
                data=data,
            )

        except PlaylistNotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail="Playlist not found",
            ) from exc

        except PlaylistOrderMismatchError as exc:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Track IDs must match the current "
                    "playlist contents"
                ),
            ) from exc

        return Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )