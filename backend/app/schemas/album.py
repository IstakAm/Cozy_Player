from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AlbumCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    release_year: int | None = Field(
        default=None,
        ge=1000,
        le=9999,
    )
    artist_id: UUID | None = None


class AlbumResponse(BaseModel):
    id: UUID
    title: str
    release_year: int | None
    artist_id: UUID | None
    cover_object_key: str | None

    model_config = ConfigDict(from_attributes=True)