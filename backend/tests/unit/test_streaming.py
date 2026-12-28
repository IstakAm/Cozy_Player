
import pytest

from app.modules.streaming.service import (
    parse_range_header,
    RangeNotSatisfiable,
)


def test_normal_range():
    result = parse_range_header(
        "bytes=0-1023",
        10000,
    )

    assert result == (0, 1023)


def test_open_ended_range():
    result = parse_range_header(
        "bytes=5000-",
        10000,
    )

    assert result == (5000, 9999)


def test_suffix_range():
    result = parse_range_header(
        "bytes=-500",
        10000,
    )

    assert result == (9500, 9999)


def test_end_clamped_to_file_size():
    result = parse_range_header(
        "bytes=9000-15000",
        10000,
    )

    assert result == (9000, 9999)


def test_invalid_range():
    with pytest.raises(RangeNotSatisfiable):
        parse_range_header(
            "bytes=15000-16000",
            10000,
        )


def test_reversed_range():
    with pytest.raises(RangeNotSatisfiable):
        parse_range_header(
            "bytes=1000-500",
            10000,
        )


def test_no_range_header():
    result = parse_range_header(
        None,
        10000,
    )

    assert result is None


def test_multiple_ranges_are_rejected():
    with pytest.raises(ValueError):
        parse_range_header(
            "bytes=0-100,200-300",
            10000,
        )
