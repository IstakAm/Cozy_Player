from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi_utils.cbv import cbv

from app.infrastructure.rate_limit import rate_limit
from app.modules.tracks.dependencies import get_track_service
from app.modules.tracks.service import TrackService
from app.schemas.track import TrackResponse
from app.modules.auth.dependencies import (
    get_current_user,
    get_current_admin,
)

router = APIRouter(
    tags=["Tracks"],
)


@cbv(router)
class TrackView:

    service: TrackService = Depends(get_track_service)

    @router.get(
        "/tracks",
        response_model=list[TrackResponse],
        dependencies=[Depends(get_current_user)],
    )
    async def list_tracks(
        self,
        offset: Annotated[int, Query(ge=0)] = 0,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
    ):
        return await self.service.get_tracks(
            offset=offset,
            limit=limit,
        )

    @router.get(
        "/tracks/{track_id}",
        response_model=TrackResponse,
        dependencies=[Depends(get_current_user)],
    )
    async def get_track(
        self,
        track_id: UUID,
    ):
        track = await self.service.get_track(track_id)

        if track is None:
            raise HTTPException(
                status_code=404,
                detail="Track not found",
            )

        return track

    @router.post(
        "/tracks/upload",
        response_model=TrackResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[
            Depends(
                rate_limit(
                    name="track-upload",
                    requests=10,
                    window_seconds=60,
                )
            ),
            Depends(get_current_admin),
        ],
    )
    async def upload_track_endpoint(
        self,
        file: UploadFile = File(...),
    ):
        try:
            return await self.service.upload_track(file)

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc