from pathlib import Path
from typing import BinaryIO

from mutagen import File as MutagenFile


SUPPORTED_EXTENSIONS = {
    ".mp3",
    ".flac",
    ".wav",
    ".ogg",
    ".opus",
    ".m4a",
}


def _get_tag(tags, key: str) -> str | None:
    if not tags:
        return None

    value = tags.get(key)

    if value is None:
        return None

    if isinstance(value, list):
        value = value[0] if value else None

    if value is None:
        return None

    return str(value).strip() or None


def _parse_number(value: str | None) -> int | None:
    if not value:
        return None

    try:
        return int(value.split("/")[0].strip())
    except (ValueError, TypeError):
        return None


def extract_metadata(file_obj: BinaryIO, filename: str) -> dict:
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError("Unsupported audio extension")

    file_obj.seek(0)

    audio = MutagenFile(file_obj, easy=True)

    if audio is None or audio.info is None:
        raise ValueError("Invalid or unsupported audio file")

    duration_ms = round(audio.info.length * 1000)

    if duration_ms <= 0:
        raise ValueError("Audio file has an invalid duration")

    tags = audio.tags

    mime_types = getattr(audio, "mime", None) or []

    content_type = (
        mime_types[0]
        if mime_types
        else "application/octet-stream"
    )

    return {
        "title": _get_tag(tags, "title")
        or Path(filename).stem,

        "artist": _get_tag(tags, "artist"),

        "album": _get_tag(tags, "album"),

        "duration_ms": duration_ms,

        "track_number": _parse_number(
            _get_tag(tags, "tracknumber")
        ),

        "disc_number": _parse_number(
            _get_tag(tags, "discnumber")
        ) or 1,

        "year": _parse_number(
            _get_tag(tags, "date")
            or _get_tag(tags, "originaldate")
        ),

        "codec": audio.__class__.__name__,

        "mime_type": content_type,
    }