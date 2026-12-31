import pytest

from pydantic import ValidationError

from app.schemas.playlist import (
    PlaylistCreate,
    PlaylistUpdate,
)

from uuid import uuid4

from app.schemas.playlist import (
    PlaylistTrackAdd,
    PlaylistReorder,
)


def test_playlist_private_by_default():

    data = PlaylistCreate(
        name="Rock Music",
    )

    assert data.is_public is False
    assert data.description is None


def test_playlist_name_stripped():

    data = PlaylistCreate(
        name="  Rock Music  ",
    )

    assert data.name == "Rock Music"


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        "a" * 256,
    ],
)
def test_invalid_playlist_name(name):

    with pytest.raises(ValidationError):
        PlaylistCreate(name=name)


def test_playlist_visibility_update():

    data = PlaylistUpdate(
        is_public=True,
    )

    assert data.model_dump(
        exclude_unset=True,
    ) == {
        "is_public": True,
    }


def test_playlist_description_removal():

    data = PlaylistUpdate(
        description=None,
    )

    assert data.model_dump(
        exclude_unset=True,
    ) == {
        "description": None,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": None},
        {"is_public": None},
        {"name": "   "},
        {"user_id": "unexpected"},
    ],
)
def test_invalid_playlist_update(payload):

    with pytest.raises(ValidationError):
        PlaylistUpdate(**payload)


def test_playlist_creation_rejects_owner():

    with pytest.raises(ValidationError):

        PlaylistCreate(
            name="Rock Music",
            user_id="unexpected",
        )



def test_playlist_track_add():

    track_id = uuid4()

    data = PlaylistTrackAdd(
        track_id=track_id,
    )

    assert data.track_id == track_id


def test_playlist_track_add_invalid_uuid():

    with pytest.raises(ValidationError):

        PlaylistTrackAdd(
            track_id="not-a-uuid",
        )


def test_playlist_reorder_preserves_order():

    track_ids = [
        uuid4(),
        uuid4(),
        uuid4(),
    ]

    data = PlaylistReorder(
        track_ids=track_ids,
    )

    assert data.track_ids == track_ids


def test_playlist_reorder_rejects_duplicates():

    track_id = uuid4()

    with pytest.raises(ValidationError):

        PlaylistReorder(
            track_ids=[
                track_id,
                track_id,
            ],
        )


def test_playlist_reorder_accepts_empty_list():

    data = PlaylistReorder(
        track_ids=[],
    )

    assert data.track_ids == []