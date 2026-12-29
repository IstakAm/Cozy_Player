import asyncio
import logging
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Track
from app.infrastructure.storage import object_storage
from app.modules.artists.repository import ArtistRepository
from app.modules.albums.repository import AlbumRepository
from app.modules.tracks.repository import TrackRepository
from app.services.metadata import extract_metadata


logger = logging.getLogger(__name__)


async def upload_track(
    db: AsyncSession,
    file: UploadFile,
) -> Track:

    if not file.filename:
        raise ValueError("Filename is required")

    filename = Path(file.filename).name

    # Determine file size without reading the whole file.
    await asyncio.to_thread(file.file.seek, 0, 2)
    file_size = await asyncio.to_thread(file.file.tell)
    await asyncio.to_thread(file.file.seek, 0)

    from app.core.config import settings

    if file_size <= 0:
        raise ValueError("Empty files are not allowed")

    if file_size > settings.MAX_UPLOAD_SIZE:
        raise ValueError("File exceeds maximum upload size")

    # Extract metadata outside the event loop.
    metadata = await asyncio.to_thread(
        extract_metadata,
        file.file,
        filename,
    )

    # Mutagen may have moved the file pointer.
    await asyncio.to_thread(file.file.seek, 0)

    object_id = uuid4()
    extension = Path(filename).suffix.lower()

    object_key = (
        f"audio/{object_id.hex[:2]}/"
        f"{object_id}{extension}"
    )

    # Store audio in MinIO first.
    await object_storage.upload_file(
        object_key=object_key,
        file_obj=file.file,
        file_size=file_size,
        content_type=metadata["mime_type"],
    )

    try:
        artists = []

        if metadata["artist"]:
            artist_repository = ArtistRepository(db)

            artist = await artist_repository.get_or_create(
                metadata["artist"],
            )

            artists.append(artist)

        album = None

        if metadata["album"]:
            album_repository = AlbumRepository(db)

            album = await album_repository.get_or_create(
                title=metadata["album"],
                artist_id=artists[0].id if artists else None,
                release_year=metadata["year"],
            )

        track = Track(
            title=metadata["title"],
            duration_ms=metadata["duration_ms"],
            track_number=metadata["track_number"],
            disc_number=metadata["disc_number"],
            original_filename=filename,
            storage_object_key=object_key,
            mime_type=metadata["mime_type"],
            file_size=file_size,
            codec=metadata["codec"],
            album=album,
            artists=artists,
        )

        track_repository = TrackRepository(db)
        track = await track_repository.create(track)

        await db.commit()

        return track

    except Exception:
        await db.rollback()

        # PostgreSQL and MinIO don't share a transaction.
        # Remove the uploaded object if database persistence fails.
        try:
            await object_storage.delete_object(object_key)
        except Exception:
            logger.exception(
                "Failed to clean up MinIO object %s",
                object_key,
            )

        raise