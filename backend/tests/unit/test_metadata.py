
from io import BytesIO

import pytest

from app.services.metadata import extract_metadata


def test_reject_unsupported_extension():
    file = BytesIO(b"not an audio file")

    with pytest.raises(ValueError, match="Unsupported"):
        extract_metadata(file, "document.pdf")


def test_reject_invalid_audio():
    file = BytesIO(b"this is not valid audio")

    with pytest.raises(ValueError, match="Invalid"):
        extract_metadata(file, "song.mp3")


def test_extract_metadata_rejects_empty_file():
    file = BytesIO(b"")

    with pytest.raises(ValueError):
        extract_metadata(file, "empty.mp3")
