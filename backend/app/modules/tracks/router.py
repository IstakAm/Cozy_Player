from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.tracks.repository import TrackRepository
from app.schemas.track import TrackResponse
from fastapi import File, UploadFile, status

from app.modules.tracks.service import upload_track
from app.infrastructure.rate_limit import rate_limit

router = APIRouter(
    prefix="/tracks",
    tags=["Tracks"],
)


DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.get(
    "",
    response_model=list[TrackResponse],
)
async def list_tracks(
    db: DBSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    repository = TrackRepository(db)

    return await repository.get_all(
        offset,
        limit,
    )


@router.get(
    "/{track_id}",
    response_model=TrackResponse,
)
async def get_track(
    track_id: UUID,
    db: DBSession,
):
    repository = TrackRepository(db)
    track = await repository.get_by_id(
        track_id,
    )

    if track is None:
        raise HTTPException(
            status_code=404,
            detail="Track not found",
        )

    return track




@router.post(
    "/upload",
    response_model=TrackResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(
            rate_limit(
                name="track-upload",
                requests=10,
                window_seconds=60,
            )
        )
    ],
)
async def upload_track_endpoint(
    db: DBSession,
    file: UploadFile = File(...),
):
    try:
        return await upload_track(db, file)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc