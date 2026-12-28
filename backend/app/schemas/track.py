from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class TrackArtistResponse(BaseModel):
    id: UUID
    name: str

    model_config = ConfigDict(from_attributes=True)


class TrackCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    duration_ms: int = Field(ge=0)
    track_number: int | None = Field(default=None, ge=1)
    disc_number: int = Field(default=1, ge=1)
    album_id: UUID | None = None
    artist_ids: list[UUID] = Field(default_factory=list)


class TrackResponse(BaseModel):
    id: UUID
    title: str
    duration_ms: int
    track_number: int | None
    disc_number: int
    album_id: UUID | None
    artists: list[TrackArtistResponse]

    model_config = ConfigDict(from_attributes=True)