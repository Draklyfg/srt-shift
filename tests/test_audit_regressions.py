"""Regression tests for the 0.1.1 audit fixes.

Each test pins a defect found by adversarial review: out-of-range
minutes/seconds being silently reinterpreted, timing-shaped text
inside dialogue being rewritten as if it were a cue, and very large
hour counts that formatted output could not parse back.
"""

import pytest

from srt_shift.core import (
    MalformedCuesError,
    format_timestamp,
    make_offset_map,
    parse_timestamp,
    transform_text,
)


# ---------------------------------------------------------------------------
# Minutes / seconds of 60 or more are invalid, never normalised
# ---------------------------------------------------------------------------

def test_parse_timestamp_rejects_out_of_range_fields():
    with pytest.raises(ValueError):
        parse_timestamp("00:00:60,000")
    with pytest.raises(ValueError):
        parse_timestamp("00:60:00,000")
    with pytest.raises(ValueError):
        parse_timestamp("00:00:90,000")


def test_out_of_range_timing_line_is_malformed_not_rewritten():
    text = "1\n00:00:90,000 --> 00:00:92,000\nHi.\n"
    out, stats = transform_text(text, make_offset_map(1))
    assert out == text  # left exactly as it was, not "normalised"
    assert stats.cues_shifted == 0
    assert stats.malformed_lines == [2]
    with pytest.raises(MalformedCuesError):
        transform_text(text, make_offset_map(1), strict=True)


def test_valid_edge_fields_still_parse():
    assert parse_timestamp("00:59:59,999") == 3_599_999
    out, stats = transform_text(
        "1\n00:59:59,999 --> 01:00:00,000\nHi.\n", make_offset_map(0.001))
    assert "01:00:00,000 --> 01:00:00,001" in out
    assert stats.cues_shifted == 1


# ---------------------------------------------------------------------------
# A timing-shaped pattern inside a text line is dialogue, not a cue
# ---------------------------------------------------------------------------

def test_timing_pattern_inside_dialogue_not_rewritten():
    text = (
        "1\n00:00:01,000 --> 00:00:02,000\n"
        "Previously: 00:00:05,000 --> 00:00:06,000 in the recap.\n"
    )
    out, stats = transform_text(text, make_offset_map(10))
    assert "00:00:11,000 --> 00:00:12,000" in out  # the real cue moved
    assert "Previously: 00:00:05,000 --> 00:00:06,000 in the recap." in out
    assert stats.cues_shifted == 1


def test_prefixed_timing_pattern_not_rewritten():
    text = "cue 00:00:01,000 --> 00:00:02,000\nHi.\n"
    out, stats = transform_text(text, make_offset_map(10))
    assert out == text
    assert stats.cues_shifted == 0


def test_leading_whitespace_timing_line_still_shifted():
    text = "1\n  00:00:01,000 --> 00:00:02,000\nHi.\n"
    out, stats = transform_text(text, make_offset_map(1))
    assert "  00:00:02,000 --> 00:00:03,000" in out
    assert stats.cues_shifted == 1


# ---------------------------------------------------------------------------
# Hours: whatever format_timestamp emits, the parsers accept back
# ---------------------------------------------------------------------------

def test_four_digit_hours_round_trip():
    ms = 1000 * 3_600_000
    assert parse_timestamp(format_timestamp(ms)) == ms


def test_four_digit_hour_timing_line_shifts():
    text = "1\n1000:00:00,000 --> 1000:00:02,000\nFar future.\n"
    out, stats = transform_text(text, make_offset_map(1))
    assert "1000:00:01,000 --> 1000:00:03,000" in out
    assert stats.cues_shifted == 1
