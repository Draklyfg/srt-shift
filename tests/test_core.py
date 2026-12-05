import pytest

from srt_shift.core import (
    MalformedCuesError,
    format_timestamp,
    make_anchor_map,
    make_offset_map,
    make_scale_map,
    parse_timestamp,
    transform_text,
)

SAMPLE = """1
00:00:01,000 --> 00:00:03,500
Hello, world.

2
00:00:04,000 --> 00:00:06,250
Second line,
spread over two rows.

"""


def test_parse_and_format_round_trip():
    assert parse_timestamp("00:01:02,500") == 62_500
    assert parse_timestamp("01:00:00,000") == 3_600_000
    assert parse_timestamp("00:00:00,007") == 7
    assert parse_timestamp("00:00:00.5") == 500  # dot separator, short frac
    assert format_timestamp(62_500) == "00:01:02,500"
    assert format_timestamp(0) == "00:00:00,000"
    assert format_timestamp(360_000_000) == "100:00:00,000"  # hours > 99


def test_parse_timestamp_rejects_garbage():
    with pytest.raises(ValueError):
        parse_timestamp("a minute in")
    with pytest.raises(ValueError):
        parse_timestamp("00:00:00")  # missing fraction


def test_offset_positive_and_negative():
    out, stats = transform_text(SAMPLE, make_offset_map(1.5))
    assert "00:00:02,500 --> 00:00:05,000" in out
    assert "00:00:05,500 --> 00:00:07,750" in out
    assert stats.cues_shifted == 2
    assert stats.clamped_cues == 0

    out, _ = transform_text(SAMPLE, make_offset_map(-0.5))
    assert "00:00:00,500 --> 00:00:03,000" in out


def test_offset_fractional_rounding():
    # 0.0004 s is 0.4 ms: rounds down; 0.0006 s rounds up to 1 ms.
    out, _ = transform_text(SAMPLE, make_offset_map(0.0004))
    assert "00:00:01,000 --> 00:00:03,500" in out
    out, _ = transform_text(SAMPLE, make_offset_map(0.0006))
    assert "00:00:01,001 --> 00:00:03,501" in out


def test_scale_map():
    out, _ = transform_text(SAMPLE, make_scale_map(2.0))
    assert "00:00:02,000 --> 00:00:07,000" in out
    with pytest.raises(ValueError):
        make_scale_map(0)
    with pytest.raises(ValueError):
        make_scale_map(-1.0)


def test_anchor_map_hits_both_anchors_and_midpoint():
    # In the file, 00:01:00 should be 00:01:02,500 and 00:11:00 should be
    # 00:11:05,000. Slope = 602500/600000... checked via the map directly.
    m = make_anchor_map(60_000, 62_500, 660_000, 665_000)
    assert m(60_000) == 62_500
    assert m(660_000) == 665_000
    # Midpoint of the two current-times maps to midpoint of the targets.
    assert m(360_000) == 363_750


def test_anchor_map_rejects_same_current_time():
    with pytest.raises(ValueError):
        make_anchor_map(60_000, 62_500, 60_000, 63_000)


def test_clamping_at_zero():
    text = "1\n00:00:01,000 --> 00:00:02,000\nToo early.\n"
    out, stats = transform_text(text, make_offset_map(-5))
    assert "00:00:00,000 --> 00:00:00,000" in out
    assert stats.clamped_cues == 1  # counted per cue, not per timestamp


def test_malformed_line_skipped_with_line_number():
    text = (
        "1\n"
        "00:00:01,000 --> 00:00:02,000\n"
        "Fine.\n"
        "\n"
        "2\n"
        "00:00:AA,000 --> later, somehow\n"
        "Broken cue.\n"
    )
    out, stats = transform_text(text, make_offset_map(1))
    assert stats.cues_shifted == 1
    assert stats.malformed_lines == [6]
    assert "00:00:AA,000 --> later, somehow" in out  # left untouched
    with pytest.raises(MalformedCuesError) as excinfo:
        transform_text(text, make_offset_map(1), strict=True)
    assert excinfo.value.line_numbers == [6]


def test_crlf_and_missing_final_newline_preserved():
    text = "1\r\n00:00:01,000 --> 00:00:02,000\r\nText."  # no trailing \n
    out, _ = transform_text(text, make_offset_map(1))
    assert out == "1\r\n00:00:02,000 --> 00:00:03,000\r\nText."


def test_extra_blank_lines_and_multiline_text_preserved():
    text = (
        "1\n00:00:01,000 --> 00:00:02,000\n"
        "line one\nline two\n\n\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nNext.\n"
    )
    out, stats = transform_text(text, make_offset_map(0))
    assert out == text
    assert stats.cues_shifted == 2


def test_cue_settings_and_dot_separator_preserved():
    text = (
        "1\n00:00:01.000 --> 00:00:02.500 X1:10 X2:600 position:90%\nHi.\n"
    )
    out, _ = transform_text(text, make_offset_map(1))
    assert "00:00:02.000 --> 00:00:03.500 X1:10 X2:600 position:90%" in out


def test_text_with_arrow_in_dialogue_is_not_a_timing_line():
    # A "-->" inside cue text with no timestamps around it counts as
    # malformed timing syntax only if it looks like a timing line; plain
    # dialogue lines are passed through and reported, never rewritten.
    text = "1\n00:00:01,000 --> 00:00:02,000\nHe said --> wait.\n"
    out, stats = transform_text(text, make_offset_map(1))
    assert "He said --> wait." in out
    assert stats.cues_shifted == 1
    assert stats.malformed_lines == []
