"""Property-style checks: round trips and independently computed maps."""

import math
import random
from fractions import Fraction

from srt_shift.core import (
    format_timestamp,
    make_anchor_map,
    make_offset_map,
    parse_timestamp,
    transform_text,
)

CANONICAL = (
    "1\n00:00:01,000 --> 00:00:03,500\nHello.\n\n"
    "2\n00:00:04,250 --> 00:00:06,000\nWorld.\n\n"
    "3\n01:02:03,004 --> 01:02:05,999\nLate cue.\n"
)


def test_shift_round_trip_is_exact():
    for offset in (1.5, -0.25, 60, 0.001, 3599.999):
        shifted, _ = transform_text(CANONICAL, make_offset_map(offset))
        back, _ = transform_text(shifted, make_offset_map(-offset))
        assert back == CANONICAL


def test_zero_offset_is_identity():
    out, stats = transform_text(CANONICAL, make_offset_map(0))
    assert out == CANONICAL
    assert stats.cues_shifted == 3


def test_anchor_map_matches_independent_interpolation():
    rng = random.Random(20261205)
    for _ in range(200):
        c1 = rng.randrange(0, 3_600_000)
        c2 = c1 + rng.randrange(1, 3_600_000)
        t1 = rng.randrange(0, 3_600_000)
        # Keep the slope positive and within a sane band.
        t2 = t1 + rng.randrange(1, 3_600_000)
        m = make_anchor_map(c1, t1, c2, t2)
        assert m(c1) == t1
        assert m(c2) == t2
        for _ in range(5):
            t = rng.randrange(0, 7_200_000)
            exact = Fraction(t1) + Fraction(t2 - t1, c2 - c1) * (t - c1)
            expected = math.floor(exact + Fraction(1, 2))  # round half up
            assert m(t) == expected


def test_overlapping_and_zero_duration_cues():
    text = (
        "1\n00:00:01,000 --> 00:00:05,000\nLong cue.\n\n"
        "2\n00:00:02,000 --> 00:00:03,000\nOverlapping.\n\n"
        "3\n00:00:04,000 --> 00:00:04,000\nInstant.\n"
    )
    out, stats = transform_text(text, make_offset_map(1))
    assert "00:00:05,000 --> 00:00:05,000" in out  # zero duration kept
    assert stats.cues_shifted == 3


def test_missing_indices_and_mixed_line_endings():
    text = (
        "00:00:01,000 --> 00:00:02,000\r\nNo index here.\r\n"
        "\n"
        "00:00:03,000 --> 00:00:04,000\nNor here.\r\n"
    )
    out, stats = transform_text(text, make_offset_map(0.5))
    assert stats.cues_shifted == 2
    assert "00:00:01,500 --> 00:00:02,500\r\n" in out
    assert "00:00:03,500 --> 00:00:04,500\n" in out


def test_parse_format_round_trip_random():
    rng = random.Random(42)
    for _ in range(500):
        ms = rng.randrange(0, 360_000_000)
        assert parse_timestamp(format_timestamp(ms)) == ms


def test_large_file():
    cues = []
    for i in range(20_000):
        start = i * 2000
        cues.append(
            f"{i + 1}\n{format_timestamp(start)} --> "
            f"{format_timestamp(start + 1500)}\nCue {i + 1}.\n"
        )
    text = "\n".join(cues)
    out, stats = transform_text(text, make_offset_map(0.25))
    assert stats.cues_shifted == 20_000
    assert "00:00:00,250 --> 00:00:01,750" in out
