from datetime import datetime
from typing import Annotated
from uuid import UUID
from pydantic import field_validator

from app.schemas.track import TrackResponse


from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


PlaylistName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=255,
    ),
]


class PlaylistCreate(BaseModel):

    name: PlaylistName

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    is_public: bool = False

    model_config = ConfigDict(extra="forbid")


class PlaylistUpdate(BaseModel):

    name: PlaylistName | None = None

    description: str | None = Field(
        default=None,
        max_length=2000,
    )

    is_public: bool | None = None

    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_update(self):

        if not self.model_fields_set:
            raise ValueError(
                "At least one field must be provided"
            )

        if "name" in self.model_fields_set:
            if self.name is None:
                raise ValueError("Name cannot be null")

        if "is_public" in self.model_fields_set:
            if self.is_public is None:
                raise ValueError(
                    "Visibility cannot be null"
                )

        return self


class PlaylistResponse(BaseModel):

    id: UUID
    user_id: UUID
    name: str
    description: str | None
    is_public: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
    )



class PlaylistTrackAdd(BaseModel):

    track_id: UUID

    model_config = ConfigDict(extra="forbid")


class PlaylistTrackResponse(BaseModel):

    track_id: UUID
    position: int
    added_at: datetime
    track: TrackResponse

    model_config = ConfigDict(
        from_attributes=True,
    )


class PlaylistDetailResponse(PlaylistResponse):

    entries: list[PlaylistTrackResponse]


class PlaylistReorder(BaseModel):

    track_ids: list[UUID]

    model_config = ConfigDict(extra="forbid")

    @field_validator("track_ids")
    @classmethod
    def validate_unique_tracks(
        cls,
        track_ids: list[UUID],
    ) -> list[UUID]:

        if len(track_ids) != len(set(track_ids)):

            raise ValueError(
                "Track IDs must be unique"
            )

        return track_ids