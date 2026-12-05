# Changelog

**English** | [简体中文](CHANGELOG.zh-CN.md)

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/).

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
