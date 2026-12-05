# srt-shift

[![CI](https://github.com/Draklyfg/srt-shift/actions/workflows/ci.yml/badge.svg)](https://github.com/Draklyfg/srt-shift/actions/workflows/ci.yml)

**English** | [简体中文](README.zh-CN.md)

Fix out-of-sync subtitles. `srt-shift` is a small offline command-line
tool that rewrites the timings in an `.srt` file — nothing else about
the file changes.

Subtitles go out of sync in two different ways, and they need two
different fixes:

- **Offset** — every line is off by the same amount. The first line
  shows up 2 seconds too late, and so does the last one. This is what
  you get when the subtitle file was made for a release with a slightly
  different intro. One constant shift fixes the whole film.
- **Drift** — the lines start out right and slide further off as the
  film goes on. Ten minutes in they're a second late; by the end it's
  five seconds. This usually means the subtitles were timed against a
  version running at a slightly different speed (a 23.976 fps vs 25 fps
  mismatch is the classic). A constant shift can't fix drift — the
  timeline itself has to be stretched.

`srt-shift` handles both, plus a plain scaling mode for when you
already know the factor.

## Install

Requires Python 3.11+. No runtime dependencies.

```bash
pip install .
```

This puts a `srt-shift` command on your PATH. You can also run it as
`python -m srt_shift` from the source tree.

## Usage

### Shift everything by a fixed offset

```bash
srt-shift movie.srt --offset -1.5
```

Moves every cue 1.5 seconds earlier (use a positive number to delay).
The result goes to `movie.shifted.srt`; the original is never touched
unless you pass `--in-place`.

### Fix drift with two anchor points

Find one line near the start and one near the end. For each, note the
time in the file and the time the line is actually spoken:

```bash
srt-shift movie.srt \
  --anchor 00:01:00,000 00:01:02,500 \
  --anchor 01:10:00,000 01:10:25,000
```

Here the line stamped `00:01:00,000` is really spoken at
`00:01:02,500`, and the one stamped `01:10:00,000` belongs at
`01:10:25,000`. The tool works out the straight line through those two
points and maps every cue through it, so cues between the anchors —
and beyond them — slide into place at the right rate.

The same thing in the other flag style, if you prefer it:

```bash
srt-shift movie.srt \
  --from-anchor 00:01:00,000 --to-anchor 00:01:02,500 \
  --from-anchor 01:10:00,000 --to-anchor 01:10:25,000
```

### Scale the timeline directly

```bash
srt-shift movie.srt --scale 1.0025
```

Multiplies every timestamp by the factor, around zero. Useful when
you know the exact speed difference; anchors are easier when you
don't.

## Which mode do I need?

Watch two lines: one in the first minutes, one near the end. If both
are off by the same amount, it's an offset. If the second is off by
more, it's drift — use anchors. Guessing a scale factor by trial and
error works too, but two anchors get it right in one pass.

## Encodings

Real-world subtitle files are not all UTF-8. `srt-shift` reads UTF-8
(with or without a BOM), UTF-16 with a BOM, and GBK/GB18030 — the
encoding most Chinese subtitle files are saved in. Detection is
automatic: BOM first, then UTF-8, then GB18030.

Output is written in the same encoding as the input by default. To
convert while you shift:

```bash
srt-shift movie.srt --offset 2 --encoding utf-8
```

## Damaged files and safety

The tool assumes mistakes will happen and tries to catch them before
they cost you a file:

- A file with no SRT timing lines in it is rejected with a plain
  explanation ("does not look like an SRT subtitle file") — feeding
  it a text file, a binary, or the wrong subtitle format produces a
  helpful message, not garbage output.
- An `--offset` larger than 600 seconds is almost certainly a typo
  (1500 instead of 1.5 is the classic — seconds vs milliseconds), so
  it is refused unless you add `--force`.
- Identical anchor points, and anchors whose target times run
  backwards, are rejected with an explanation of what to check.
- Messages are plain language, in English or Chinese: use
  `--lang zh`, or a Chinese locale, for Chinese messages.
- The input file is never overwritten unless you pass `--in-place`.
  An `--output` path pointing at the input is refused.
- Only the two timestamps on each timing line are rewritten. Cue text,
  multi-line cues, styling, cue settings after the timestamps, blank
  lines, CRLF line endings — all preserved as they were.
- A timing line that can't be parsed is reported with its line number
  and left unchanged; the rest of the file is still processed. With
  `--strict`, the tool fails instead and writes nothing.
- Timestamps that would move before `00:00:00,000` are clamped to
  zero, with a warning telling you how many were clamped.

## Limitations

- SRT only. Other formats (ASS, VTT) have their own timing syntax and
  are not supported.
- The anchor fix assumes drift is linear — one constant speed
  difference. If a file was assembled from pieces timed at different
  rates, no single straight line will fix all of it; split the file
  and fix each piece.
- Files that are neither UTF-8 nor GB18030 (and carry no BOM) can't be
  detected reliably and are rejected with an explanation.

## Development

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest
.venv/bin/python -m pytest -q
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for more.

## License

MIT. See [LICENSE](LICENSE).
