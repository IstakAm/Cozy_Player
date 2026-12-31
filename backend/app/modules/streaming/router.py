from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import StreamingResponse
from fastapi_utils.cbv import cbv

from app.modules.streaming.dependencies import get_streaming_service
from app.modules.streaming.service import (
    RangeNotSatisfiable,
    StreamingService,
    parse_range_header,
)
from app.modules.auth.dependencies import get_current_user

router = APIRouter(
    tags=["Streaming"],
)


@cbv(router)
class StreamingView:

    service: StreamingService = Depends(get_streaming_service)

    @router.get(
        "/tracks/{track_id}/stream",
        dependencies=[Depends(get_current_user)],
    )
    async def stream_track(
        self,
        track_id: UUID,
        range_header: Annotated[
            str | None,
            Header(alias="Range"),
        ] = None,
    ):
        track = await self.service.get_track_for_stream(
            track_id,
        )

        if track is None:
            raise HTTPException(
                status_code=404,
                detail="Track not found",
            )

        file_size = track.file_size

        if file_size <= 0:
            raise HTTPException(
                status_code=500,
                detail="Invalid stored file size",
            )

        try:
            requested_range = parse_range_header(
                range_header,
                file_size,
            )

        except RangeNotSatisfiable as exc:
            raise HTTPException(
                status_code=416,
                detail="Requested range is not satisfiable",
                headers={
                    "Content-Range": f"bytes */{file_size}",
                },
            ) from exc

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            ) from exc

        if requested_range is None:
            start = None
            end = None
            content_length = file_size
            status_code = 200

        else:
            start, end = requested_range
            content_length = end - start + 1
            status_code = 206

        headers = {
            "Accept-Ranges": "bytes",
            "Content-Length": str(content_length),
            "Content-Disposition": (
                f"inline; filename*=UTF-8''"
                f"{quote(track.original_filename, safe='')}"
            ),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        }

        if requested_range is not None:
            headers["Content-Range"] = (
                f"bytes {start}-{end}/{file_size}"
            )

        return StreamingResponse(
            self.service.stream_object(
                object_key=track.storage_object_key,
                start=start,
                end=end,
            ),
            status_code=status_code,
            media_type=track.mime_type,
            headers=headers,
        )