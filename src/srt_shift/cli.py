"""Command-line interface for srt-shift.

User-facing messages are plain language and bilingual: English by
default, Chinese with --lang zh (or a Chinese locale / SRT_SHIFT_LANG).
Every expected failure — wrong file, typo'd offset, backwards anchors
— gets a message saying what happened and what to do next, never a
traceback.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path

from . import __version__
from .core import (
    ENCODING_CHOICES,
    DecodedText,
    MalformedCuesError,
    TimeMap,
    decode_subtitle,
    encode_as,
    make_anchor_map,
    make_offset_map,
    make_scale_map,
    parse_timestamp,
    transform_text,
)

# Offsets past this are almost always a typo (1500 the classic: seconds
# vs milliseconds). --force overrides.
MAX_PLAUSIBLE_OFFSET = 600.0

MESSAGES = {
    "en": {
        "no_such_file": "error: no such file: {path}",
        "read_failed": "error: could not read {path}: {reason}",
        "not_srt": (
            "error: {path} does not look like an SRT subtitle file: no "
            "timing lines like '00:00:01,000 --> 00:00:03,000' were "
            "found in it. Nothing was written. If this is a subtitle in "
            "another format (ASS, VTT, ...), convert it to SRT first."
        ),
        "decode_failed": "error: {path}: {reason}",
        "overwrite_refused": (
            "error: the output would overwrite the input file. Pass "
            "--in-place if rewriting the file itself is what you want."
        ),
        "in_place_with_output": "--in-place cannot be combined with --output",
        "offset_too_large": (
            "error: an offset of {offset} seconds is over {limit} "
            "seconds — that is almost certainly a typo. If you meant "
            "milliseconds, divide by 1000 (1500 ms = --offset 1.5). If "
            "you really do want to move every subtitle by that much, "
            "add --force."
        ),
        "mode_count": "choose exactly one timing mode: --offset, --scale, or anchors",
        "anchor_count_pairs": "--anchor must be given exactly twice",
        "anchor_count_fromto": (
            "anchor mode needs two --from-anchor and two --to-anchor "
            "values (or two --anchor CURRENT TARGET pairs)"
        ),
        "bad_timestamp": "not a valid timestamp: {value!r} (expected HH:MM:SS,mmm)",
        "offset_not_finite": "offset must be a finite number of seconds",
        "scale_bad": (
            "scale factor must be between 0 and 10 (for frame-rate "
            "fixes it is normally within a few percent of 1.0)"
        ),
        "anchor_same": (
            "the two anchor points are the same time in the file; "
            "pick two different lines, one near the start and one "
            "near the end"
        ),
        "anchor_backwards": (
            "the anchor points run backwards: as file time increases, "
            "the target times must also increase. Check that each "
            "anchor pairs a time from the file with the time that same "
            "line is actually spoken"
        ),
        "strict_failed": "error: {reason}; nothing was written",
        "encode_failed": (
            "error: some characters cannot be written in the {enc} "
            "encoding. Try --encoding utf-8 instead. Nothing was written."
        ),
        "write_failed": "error: could not write {path}: {reason}",
        "malformed_warning": (
            "warning: line {lineno}: timing line not understood, left unchanged"
        ),
        "clamped_warning": (
            "warning: {count} cue(s) would have moved before "
            "00:00:00,000 and were clamped to start at zero"
        ),
        "summary": "{count} cue(s) adjusted -> {path}",
    },
    "zh": {
        "no_such_file": "错误：文件不存在：{path}",
        "read_failed": "错误：读不了 {path}：{reason}",
        "not_srt": (
            "错误：{path} 看起来不是 SRT 字幕文件：里面找不到 "
            "“00:00:01,000 --> 00:00:03,000” 这样的时间行。什么都没写。"
            "如果这是其他格式的字幕（ASS、VTT 等），请先转成 SRT。"
        ),
        "decode_failed": "错误：{path}：{reason}",
        "overwrite_refused": (
            "错误：输出会覆盖原文件。如果确实想直接改原文件，请加 "
            "--in-place。"
        ),
        "in_place_with_output": "--in-place 不能和 --output 一起用",
        "offset_too_large": (
            "错误：偏移量 {offset} 秒超过了 {limit} 秒，这几乎肯定是"
            "打错了。如果你的意思是毫秒，要除以 1000（1500 毫秒 = "
            "--offset 1.5）。如果确实要把所有字幕移动这么多，请加 "
            "--force。"
        ),
        "mode_count": "必须恰好选一种模式：--offset、--scale 或锚点",
        "anchor_count_pairs": "--anchor 必须恰好给两次",
        "anchor_count_fromto": (
            "锚点模式需要两个 --from-anchor 和两个 --to-anchor"
            "（或两个 --anchor 当前时间 目标时间）"
        ),
        "bad_timestamp": "时间戳格式不对：{value!r}（应为 HH:MM:SS,mmm）",
        "offset_not_finite": "偏移量必须是有限的秒数",
        "scale_bad": (
            "缩放系数必须在 0 和 10 之间（修帧率差时通常在 1.0 上下"
            "几个百分点）"
        ),
        "anchor_same": (
            "两个锚点在文件里是同一个时间；请选两句不同的台词，一句"
            "靠开头，一句靠结尾"
        ),
        "anchor_backwards": (
            "锚点顺序反了：文件时间变大时，目标时间也必须变大。请"
            "检查每个锚点是不是把文件里的时间和那句台词实际说出的"
            "时间正确配对"
        ),
        "strict_failed": "错误：{reason}；什么都没写",
        "encode_failed": (
            "错误：有些字符没法用 {enc} 编码写出。试试 --encoding "
            "utf-8。什么都没写。"
        ),
        "write_failed": "错误：写不了 {path}：{reason}",
        "malformed_warning": "警告：第 {lineno} 行的时间行看不懂，已保持原样",
        "clamped_warning": (
            "警告：{count} 条字幕平移后会早于 00:00:00,000，已钳到零点"
        ),
        "summary": "已调整 {count} 条字幕 -> {path}",
    },
}


def _detect_lang(explicit: str | None) -> str:
    if explicit:
        return explicit
    for var in ("SRT_SHIFT_LANG", "LC_ALL", "LANG"):
        value = os.environ.get(var, "")
        if value:
            return "zh" if value.lower().startswith("zh") else "en"
    return "en"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="srt-shift",
        description=(
            "Fix out-of-sync SRT subtitles: shift every cue by a constant "
            "offset, or stretch the timeline to undo drift."
        ),
    )
    parser.add_argument("input", help="input .srt file")
    parser.add_argument(
        "-o",
        "--output",
        help="output file (default: <input>.shifted.srt next to the input)",
    )
    parser.add_argument(
        "--in-place",
        action="store_true",
        help="rewrite the input file itself (cannot be combined with --output)",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="fail on malformed timing lines instead of skipping them",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="allow implausibly large offsets (over 600 seconds)",
    )
    parser.add_argument(
        "--encoding",
        choices=ENCODING_CHOICES,
        default=None,
        help="write the output in this encoding (default: same as input)",
    )
    parser.add_argument(
        "--lang",
        choices=("en", "zh"),
        default=None,
        help="language for messages (default: from locale, else English)",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )

    mode = parser.add_argument_group("timing mode (exactly one is required)")
    mode.add_argument(
        "--offset",
        type=float,
        metavar="SECONDS",
        help="shift every cue by this many seconds (may be negative, "
        "e.g. --offset -1.5 moves subtitles 1.5 s earlier)",
    )
    mode.add_argument(
        "--scale",
        type=float,
        metavar="FACTOR",
        help="multiply every timestamp by FACTOR, around zero "
        "(e.g. 1.0025 for subtitles that fall behind by 0.25%%)",
    )
    mode.add_argument(
        "--anchor",
        nargs=2,
        action="append",
        metavar=("CURRENT", "TARGET"),
        help="anchor point: a time as it is in the file, and the time it "
        "should be. Give exactly two to fix drift, e.g. "
        "--anchor 00:01:00,000 00:01:02,500 --anchor 01:10:00,000 01:10:25,000",
    )
    mode.add_argument(
        "--from-anchor",
        action="append",
        metavar="TIME",
        help="alternative anchor style: a time as it is in the file. "
        "Give twice, paired in order with two --to-anchor values.",
    )
    mode.add_argument(
        "--to-anchor",
        action="append",
        metavar="TIME",
        help="alternative anchor style: where the matching --from-anchor "
        "time should land. Give twice.",
    )
    return parser


def _parse_anchor_time(msg: dict, value: str) -> int:
    try:
        return parse_timestamp(value)
    except ValueError:
        raise ValueError(msg["bad_timestamp"].format(value=value)) from None


def _resolve_time_map(args: argparse.Namespace, msg: dict) -> TimeMap:
    """Turn the parsed arguments into a TimeMap, or raise ValueError."""
    modes = [
        args.offset is not None,
        args.scale is not None,
        bool(args.anchor) or bool(args.from_anchor) or bool(args.to_anchor),
    ]
    if sum(modes) != 1:
        raise ValueError(msg["mode_count"])
    if args.offset is not None:
        if not math.isfinite(args.offset):
            raise ValueError(msg["offset_not_finite"])
        return make_offset_map(args.offset)
    if args.scale is not None:
        if not math.isfinite(args.scale) or not 0 < args.scale < 10:
            raise ValueError(msg["scale_bad"])
        return make_scale_map(args.scale)

    pairs: list[tuple[int, int]] = []
    if args.anchor:
        if len(args.anchor) != 2:
            raise ValueError(msg["anchor_count_pairs"])
        pairs = [
            (_parse_anchor_time(msg, cur), _parse_anchor_time(msg, tgt))
            for cur, tgt in args.anchor
        ]
    else:
        froms = args.from_anchor or []
        tos = args.to_anchor or []
        if len(froms) != 2 or len(tos) != 2:
            raise ValueError(msg["anchor_count_fromto"])
        pairs = [
            (_parse_anchor_time(msg, cur), _parse_anchor_time(msg, tgt))
            for cur, tgt in zip(froms, tos)
        ]
    (c1, t1), (c2, t2) = pairs
    if c1 == c2:
        raise ValueError(msg["anchor_same"])
    if (t2 - t1) * (c2 - c1) <= 0:
        raise ValueError(msg["anchor_backwards"])
    return make_anchor_map(c1, t1, c2, t2)


def _default_output(input_path: Path) -> Path:
    if input_path.suffix:
        return input_path.with_name(
            f"{input_path.stem}.shifted{input_path.suffix}"
        )
    return input_path.with_name(input_path.name + ".shifted.srt")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    msg = MESSAGES[_detect_lang(args.lang)]

    try:
        time_map = _resolve_time_map(args, msg)
    except ValueError as exc:
        parser.error(str(exc))

    if (
        args.offset is not None
        and abs(args.offset) > MAX_PLAUSIBLE_OFFSET
        and not args.force
    ):
        print(
            msg["offset_too_large"].format(
                offset=args.offset, limit=int(MAX_PLAUSIBLE_OFFSET)
            ),
            file=sys.stderr,
        )
        return 2

    if args.in_place and args.output:
        parser.error(msg["in_place_with_output"])

    input_path = Path(args.input)
    if not input_path.is_file():
        print(msg["no_such_file"].format(path=input_path), file=sys.stderr)
        return 1
    output_path = (
        input_path
        if args.in_place
        else Path(args.output)
        if args.output
        else _default_output(input_path)
    )
    if output_path.resolve() == input_path.resolve() and not args.in_place:
        print(msg["overwrite_refused"], file=sys.stderr)
        return 1

    try:
        raw = input_path.read_bytes()
    except OSError as exc:
        print(
            msg["read_failed"].format(path=input_path, reason=exc.strerror or exc),
            file=sys.stderr,
        )
        return 1
    try:
        decoded = decode_subtitle(raw)
    except ValueError as exc:
        print(
            msg["decode_failed"].format(path=input_path, reason=exc),
            file=sys.stderr,
        )
        return 1

    try:
        new_text, stats = transform_text(decoded.text, time_map, strict=args.strict)
    except MalformedCuesError as exc:
        print(msg["strict_failed"].format(reason=exc), file=sys.stderr)
        return 2

    if stats.cues_shifted == 0 and not stats.malformed_lines:
        print(msg["not_srt"].format(path=input_path), file=sys.stderr)
        return 1

    shifted = DecodedText(new_text, decoded.codec, decoded.bom)
    try:
        payload = encode_as(shifted, args.encoding)
    except UnicodeEncodeError:
        print(
            msg["encode_failed"].format(enc=args.encoding or decoded.codec),
            file=sys.stderr,
        )
        return 1
    try:
        output_path.write_bytes(payload)
    except OSError as exc:
        print(
            msg["write_failed"].format(
                path=output_path, reason=exc.strerror or exc
            ),
            file=sys.stderr,
        )
        return 1

    for lineno in stats.malformed_lines:
        print(msg["malformed_warning"].format(lineno=lineno), file=sys.stderr)
    if stats.clamped_cues:
        print(
            msg["clamped_warning"].format(count=stats.clamped_cues),
            file=sys.stderr,
        )
    print(msg["summary"].format(count=stats.cues_shifted, path=output_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
