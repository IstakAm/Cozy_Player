from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Playlist
from app.modules.playlists.exceptions import (
    PlaylistNotFoundError,
)
from app.modules.playlists.repository import (
    PlaylistRepository,
)
from app.schemas.playlist import (
    PlaylistCreate,
    PlaylistUpdate,
)


from datetime import datetime, timezone

from app.db.models import PlaylistTrack

from app.modules.tracks.repository import TrackRepository

from app.modules.playlists.exceptions import (
    TrackAlreadyInPlaylistError,
    TrackNotFoundError,
)

from app.schemas.playlist import PlaylistTrackAdd

from app.modules.playlists.exceptions import (
    TrackNotInPlaylistError,
)

from app.modules.playlists.exceptions import (
    PlaylistOrderMismatchError,
)

from app.schemas.playlist import PlaylistReorder

class PlaylistService:
    """Handles playlist business logic."""

    def __init__(
        self,
        db: AsyncSession,
        repository: PlaylistRepository,
        track_repository: TrackRepository,
    ):
        self.db = db
        self.repository = repository
        self.track_repository = track_repository

    async def create_playlist(
        self,
        user_id: UUID,
        data: PlaylistCreate,
    ) -> Playlist:

        playlist = Playlist(
            user_id=user_id,
            name=data.name,
            description=data.description,
            is_public=data.is_public,
        )

        try:
            playlist = await self.repository.create(
                playlist,
            )

            await self.db.commit()

            return playlist

        except Exception:
            await self.db.rollback()
            raise

    async def get_playlists(
        self,
        user_id: UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Playlist]:

        return await self.repository.get_owned(
            user_id=user_id,
            offset=offset,
            limit=limit,
        )

    async def get_playlist(
        self,
        playlist_id: UUID,
        user_id: UUID,
    ) -> Playlist:

        playlist = await self.repository.get_visible_detail(
            playlist_id=playlist_id,
            user_id=user_id,
        )

        if playlist is None:
            raise PlaylistNotFoundError()

        return playlist

    async def update_playlist(
        self,
        playlist_id: UUID,
        user_id: UUID,
        data: PlaylistUpdate,
    ) -> Playlist:

        try:
            playlist = (
                await self.repository.get_owned_for_update(
                    playlist_id=playlist_id,
                    user_id=user_id,
                )
            )

            if playlist is None:
                raise PlaylistNotFoundError()

            updates = data.model_dump(
                exclude_unset=True,
            )

            for field, value in updates.items():
                setattr(playlist, field, value)

            playlist = await self.repository.save(
                playlist,
            )

            await self.db.commit()

            return playlist

        except Exception:
            await self.db.rollback()
            raise

    async def delete_playlist(
        self,
        playlist_id: UUID,
        user_id: UUID,
    ) -> None:

        try:
            playlist = (
                await self.repository.get_owned_for_update(
                    playlist_id=playlist_id,
                    user_id=user_id,
                )
            )

            if playlist is None:
                raise PlaylistNotFoundError()

            await self.repository.delete(playlist)

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise


    async def add_track(
    self,
    playlist_id: UUID,
    user_id: UUID,
    data: PlaylistTrackAdd,
    ) -> PlaylistTrack:

        try:
            playlist = (
                await self.repository.get_owned_for_update(
                    playlist_id=playlist_id,
                    user_id=user_id,
                )
            )

            if playlist is None:
                raise PlaylistNotFoundError()

            track = await self.track_repository.get_by_id(
                data.track_id,
            )

            if track is None:
                raise TrackNotFoundError()

            already_exists = await self.repository.has_track(
                playlist_id=playlist.id,
                track_id=track.id,
            )

            if already_exists:
                raise TrackAlreadyInPlaylistError()

            position = await self.repository.get_next_position(
                playlist.id,
            )

            entry = PlaylistTrack(
                playlist_id=playlist.id,
                track=track,
                position=position,
            )

            # A content change also updates the playlist timestamp.
            playlist.updated_at = datetime.now(timezone.utc)

            entry = await self.repository.create_entry(
                entry,
            )

            await self.db.commit()

            return entry

        except Exception:
            await self.db.rollback()
            raise



    async def remove_track(
    self,
    playlist_id: UUID,
    user_id: UUID,
    track_id: UUID,
    ) -> None:

        try:
            playlist = (
                await self.repository.get_owned_for_update(
                    playlist_id=playlist_id,
                    user_id=user_id,
                )
            )

            if playlist is None:
                raise PlaylistNotFoundError()

            removed_position = (
                await self.repository.delete_entry(
                    playlist_id=playlist.id,
                    track_id=track_id,
                )
            )

            if removed_position is None:
                raise TrackNotInPlaylistError()

            await self.repository.compact_positions(
                playlist_id=playlist.id,
                removed_position=removed_position,
            )

            playlist.updated_at = datetime.now(timezone.utc)

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise


    async def reorder_tracks(
    self,
    playlist_id: UUID,
    user_id: UUID,
    data: PlaylistReorder,
    ) -> None:

        try:
            playlist = (
                await self.repository.get_owned_for_update(
                    playlist_id=playlist_id,
                    user_id=user_id,
                )
            )

            if playlist is None:
                raise PlaylistNotFoundError()

            current_order = (
                await self.repository.get_ordered_track_ids(
                    playlist.id,
                )
            )

            requested_order = data.track_ids

            if (
                len(current_order) != len(requested_order)
                or set(current_order) != set(requested_order)
            ):
                raise PlaylistOrderMismatchError()

            # Avoid unnecessary database updates.
            if current_order == requested_order:

                await self.db.commit()

                return

            await self.repository.reorder_entries(
                playlist_id=playlist.id,
                track_ids=requested_order,
            )

            playlist.updated_at = datetime.now(timezone.utc)

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise