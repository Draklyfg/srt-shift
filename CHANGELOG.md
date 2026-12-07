# Changelog

**English** | [简体中文](CHANGELOG.zh-CN.md)

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/).

## [0.1.1] - 2026-12-07

### Fixed

- Timing lines whose minutes or seconds are 60 or more (e.g.
  `00:00:90,000`) were silently reinterpreted — 90 seconds was
  rewritten as `00:01:30,000` even by a zero offset. They are now
  treated as malformed: reported by line number and left unchanged
  (and `--strict` fails on them, as with other malformed lines).
  Anchor timestamps given on the command line are rejected the same
  way instead of being quietly normalised.
- A timing-shaped pattern inside a line of text — dialogue quoting a
  time range, for example — was rewritten as if it were a cue timing
  line. Only timestamps at the start of a line (after optional
  whitespace) are treated as cue timings now; anything else is cue
  text and passes through untouched.
- Timestamps with more than three hour digits (which
  `format_timestamp` itself can produce past 999 hours) parse back
  again, so formatting and parsing round-trip at any hour count.

## [0.1.0] - 2026-12-05

### Added

- `--offset SECONDS` mode: shift every cue by a constant amount
  (fractional and negative values supported).
- Anchor mode for drift: two `--anchor CURRENT TARGET` pairs (or the
  `--from-anchor` / `--to-anchor` style) define a linear map for the
  whole timeline.
- `--scale FACTOR` mode: multiply all timestamps by a factor.
- Encoding support: UTF-8 (with or without BOM), UTF-16 with BOM, and
  GBK/GB18030 input; output defaults to the input encoding, with
  `--encoding` to convert.
- Byte-preserving rewrite: only timestamps change; cue text, settings,
  blank lines and line endings pass through untouched.
- Malformed timing lines are reported by line number and skipped;
  `--strict` turns them into a hard failure that writes nothing.
- Timestamps that would go below zero are clamped, with a warning
  that counts the affected cues.
- Foolproofing: files with no SRT timing lines are rejected with a
  plain explanation; offsets over 600 s need `--force` (the
  seconds/milliseconds typo guard); identical or backwards anchors
  are rejected with guidance; binary files are detected and refused.
- Bilingual messages: English by default, Chinese via `--lang zh`
  or a Chinese locale. No failure path prints a traceback.
- The input file is never overwritten unless `--in-place` is given.
