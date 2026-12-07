"""Core logic for srt-shift: timestamp parsing, time mapping, encoding.

The transform works line by line. Only the two timestamps on a cue's
timing line are rewritten; every other byte of the file — cue text,
blank lines, cue settings, line endings — is passed through untouched.
That keeps multi-line cues, styling tags and odd-but-harmless formatting
exactly as they were.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Callable

# A cue timing line: start --> end, optionally followed by cue settings
# (e.g. "X1:10 X2:600 position:90%"). The separator before the fractional
# part is usually a comma; some files use a dot, which we preserve.
# Hours take any number of digits so that format_timestamp output
# always parses back. Minutes and seconds must be two digits *and*
# below 60 — that range check lives in transform_text/parse_timestamp,
# because a regex cannot express it.
TIMING_RE = re.compile(
    r"(?P<h1>\d+):(?P<m1>\d{2}):(?P<s1>\d{2})(?P<sep1>[,.])(?P<f1>\d{1,3})"
    r"(?P<arrow>\s*-->\s*)"
    r"(?P<h2>\d+):(?P<m2>\d{2}):(?P<s2>\d{2})(?P<sep2>[,.])(?P<f2>\d{1,3})"
)

# A standalone timestamp, as used for --anchor values on the command line.
TIMESTAMP_RE = re.compile(r"^(\d+):(\d{2}):(\d{2})[,.](\d{1,3})$")

TimeMap = Callable[[int], int]


class MalformedCuesError(ValueError):
    """Raised in strict mode when timing lines cannot be parsed."""

    def __init__(self, line_numbers: list[int]):
        self.line_numbers = line_numbers
        joined = ", ".join(str(n) for n in line_numbers)
        super().__init__(f"malformed timing line(s) at line(s): {joined}")


@dataclass
class TransformStats:
    cues_shifted: int = 0
    clamped_cues: int = 0  # cues where a timestamp had to be clamped to 0
    malformed_lines: list[int] = field(default_factory=list)


def _frac_to_ms(frac: str) -> int:
    return int(frac.ljust(3, "0"))


def _parts_to_ms(h: str, m: str, s: str, frac: str) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + _frac_to_ms(frac)


def parse_timestamp(text: str) -> int:
    """Parse 'HH:MM:SS,mmm' (dot also accepted) into milliseconds."""
    match = TIMESTAMP_RE.match(text.strip())
    if not match:
        raise ValueError(
            f"not a valid timestamp: {text!r} (expected HH:MM:SS,mmm)"
        )
    h, m, s, frac = match.groups()
    if int(m) >= 60 or int(s) >= 60:
        raise ValueError(
            f"not a valid timestamp: {text!r} (minutes and seconds "
            "must be below 60)"
        )
    return _parts_to_ms(h, m, s, frac)


def format_timestamp(ms: int, sep: str = ",") -> str:
    """Format milliseconds as 'HH:MM:SS,mmm'. Hours are not capped at 99."""
    if ms < 0:
        ms = 0
    hours, rem = divmod(ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{millis:03d}"


def _round_ms(value: float) -> int:
    return int(math.floor(value + 0.5))


def make_offset_map(offset_seconds: float) -> TimeMap:
    if not math.isfinite(offset_seconds):
        raise ValueError("offset must be a finite number of seconds")
    offset_ms = _round_ms(offset_seconds * 1000)
    return lambda t: t + offset_ms


def make_scale_map(factor: float) -> TimeMap:
    if not math.isfinite(factor) or not 0 < factor < 10:
        raise ValueError(
            "scale factor must be between 0 and 10 (for frame-rate "
            "fixes it is normally within a few percent of 1.0)"
        )
    return lambda t: _round_ms(t * factor)


def make_anchor_map(
    current1: int, target1: int, current2: int, target2: int
) -> TimeMap:
    """Linear map sending current1->target1 and current2->target2 (all ms).

    This is the drift fix: two known-good points pin down both the offset
    and the rate, so cues between and beyond the anchors slide into place.
    """
    if current1 == current2:
        raise ValueError(
            "the two anchor points are the same time in the file; "
            "pick two different lines, one near the start and one "
            "near the end"
        )
    slope = (target2 - target1) / (current2 - current1)
    if slope <= 0:
        raise ValueError(
            "the anchor points run backwards: as file time increases, "
            "the target times must also increase. Check that each "
            "--anchor pairs a time from the file with the time that "
            "same line is actually spoken"
        )
    intercept = target1 - slope * current1
    return lambda t: _round_ms(slope * t + intercept)


def _looks_like_timing(line: str) -> bool:
    """Heuristic: does this '-->' line look like a broken timing line?

    Dialogue can contain an arrow ("he said --> wait"); that is not a
    malformed cue. A line whose part before the arrow holds digits and a
    colon almost certainly was meant to be a timestamp.
    """
    prefix = line.split("-->", 1)[0]
    return ":" in prefix and any(ch.isdigit() for ch in prefix)


def transform_text(
    text: str, time_map: TimeMap, *, strict: bool = False
) -> tuple[str, TransformStats]:
    """Rewrite every cue timing line in *text* through *time_map*.

    Lines that look like timing lines (an arrow preceded by digits and a
    colon) but do not parse are malformed: their line numbers are
    collected and the lines are left unchanged, unless *strict* is set,
    in which case MalformedCuesError is raised and nothing is written by
    the caller.
    """
    stats = TransformStats()
    out_lines: list[str] = []
    for lineno, raw_line in enumerate(text.splitlines(keepends=True), start=1):
        # Split off the line ending so it survives untouched (CRLF or LF,
        # and a missing final newline stays missing).
        if raw_line.endswith("\r\n"):
            body, ending = raw_line[:-2], "\r\n"
        elif raw_line.endswith(("\n", "\r")):
            body, ending = raw_line[:-1], raw_line[-1]
        else:
            body, ending = raw_line, ""

        match = TIMING_RE.search(body)
        if match is not None and (
            body[: match.start()].strip()
            or int(match["m1"]) >= 60
            or int(match["s1"]) >= 60
            or int(match["m2"]) >= 60
            or int(match["s2"]) >= 60
        ):
            # Not a cue timing line after all: either the timestamps
            # sit inside a line of text (dialogue quoting a time range
            # is cue text, and cue text is never rewritten), or the
            # minutes/seconds are out of range, which makes it a
            # broken timing line rather than one to silently
            # "normalise" into a different time.
            match = None
        if match is None:
            if "-->" in body and _looks_like_timing(body):
                stats.malformed_lines.append(lineno)
            out_lines.append(raw_line)
            continue

        start = _parts_to_ms(
            match["h1"], match["m1"], match["s1"], match["f1"]
        )
        end = _parts_to_ms(match["h2"], match["m2"], match["s2"], match["f2"])
        new_start, new_end = time_map(start), time_map(end)
        if new_start < 0 or new_end < 0:
            stats.clamped_cues += 1
        replacement = (
            format_timestamp(new_start, match["sep1"])
            + match["arrow"]
            + format_timestamp(new_end, match["sep2"])
        )
        body = body[: match.start()] + replacement + body[match.end() :]
        stats.cues_shifted += 1
        out_lines.append(body + ending)

    if strict and stats.malformed_lines:
        raise MalformedCuesError(stats.malformed_lines)
    return "".join(out_lines), stats


# --- Encoding -----------------------------------------------------------

_UTF8_BOM = b"\xef\xbb\xbf"
_UTF16_LE_BOM = b"\xff\xfe"
_UTF16_BE_BOM = b"\xfe\xff"


@dataclass
class DecodedText:
    text: str
    codec: str  # codec that reproduces the original bytes
    bom: bytes = b""  # byte-order mark to write back, if any

    def encode(self) -> bytes:
        return self.bom + self.text.encode(self.codec)


def decode_subtitle(data: bytes) -> DecodedText:
    """Decode subtitle bytes: BOM first, then UTF-8, then GB18030.

    GB18030 is a superset of GBK, so files saved by the common Chinese
    subtitle tools decode correctly through it.
    """
    if data.startswith(_UTF8_BOM):
        return DecodedText(data.decode("utf-8-sig"), "utf-8", _UTF8_BOM)
    if data.startswith(_UTF16_LE_BOM):
        return DecodedText(
            data[len(_UTF16_LE_BOM) :].decode("utf-16-le"),
            "utf-16-le",
            _UTF16_LE_BOM,
        )
    if data.startswith(_UTF16_BE_BOM):
        return DecodedText(
            data[len(_UTF16_BE_BOM) :].decode("utf-16-be"),
            "utf-16-be",
            _UTF16_BE_BOM,
        )
    if b"\x00" in data:
        raise ValueError(
            "the file contains NUL bytes, so it looks like a binary "
            "file rather than a text subtitle file"
        )
    try:
        return DecodedText(data.decode("utf-8"), "utf-8")
    except UnicodeDecodeError:
        pass
    try:
        return DecodedText(data.decode("gb18030"), "gb18030")
    except UnicodeDecodeError as exc:
        raise ValueError(
            "could not decode the file as UTF-8 or GB18030; "
            "convert it to one of those encodings first"
        ) from exc


# Encodings the user may request explicitly with --encoding.
ENCODING_CHOICES = ("utf-8", "utf-8-sig", "gbk", "gb18030")


def encode_as(decoded: DecodedText, encoding: str | None) -> bytes:
    """Encode for writing. None means 'same encoding as the input'."""
    if encoding is None:
        return decoded.encode()
    if encoding == "utf-8":
        return decoded.text.encode("utf-8")
    if encoding == "utf-8-sig":
        return _UTF8_BOM + decoded.text.encode("utf-8")
    return decoded.text.encode(encoding)  # gbk / gb18030
