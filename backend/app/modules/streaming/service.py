
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Track
from app.modules.tracks.repository import TrackRepository


class RangeNotSatisfiable(Exception):
    pass


def parse_range_header(
    range_header: str | None,
    file_size: int,
) -> tuple[int, int] | None:

    if range_header is None:
        return None

    unit, separator, value = range_header.partition("=")

    if (
        not separator
        or unit.strip() != "bytes"
        or "," in value
    ):
        raise ValueError("Invalid or unsupported Range header")

    start_str, separator, end_str = value.strip().partition("-")

    if not separator or (not start_str and not end_str):
        raise ValueError("Invalid Range header")

    try:
        # Suffix range: bytes=-500
        if not start_str:
            suffix_length = int(end_str)

            if suffix_length <= 0:
                raise RangeNotSatisfiable

            start = max(file_size - suffix_length, 0)
            end = file_size - 1

        else:
            start = int(start_str)
            end = int(end_str) if end_str else file_size - 1

            if start < 0 or end < 0:
                raise ValueError

            if start >= file_size or start > end:
                raise RangeNotSatisfiable

            # Clamp the end to the end of the file.
            end = min(end, file_size - 1)

    except ValueError as exc:
        raise ValueError("Invalid Range header") from exc

    if file_size <= 0:
        raise RangeNotSatisfiable

    return start, end


async def get_track_for_stream(
    db: AsyncSession,
    track_id: UUID,
) -> Track | None:

    repository = TrackRepository(db)

    return await repository.get_by_id(track_id)