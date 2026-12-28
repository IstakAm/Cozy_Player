from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ArtistCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    sort_name: str | None = Field(default=None, max_length=255)
    biography: str | None = None


class ArtistResponse(BaseModel):
    id: UUID
    name: str
    sort_name: str | None
    biography: str | None

    model_config = ConfigDict(from_attributes=True)