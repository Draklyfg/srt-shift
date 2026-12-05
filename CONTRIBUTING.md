# Contributing

**English** | [简体中文](CONTRIBUTING.zh-CN.md)

Thanks for taking a look. This is a small, single-purpose tool and
the contribution bar matches: keep it dependency-free, keep it
boring, and don't break people's subtitle files.

## Development setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e . pytest
```

Run the tests:

```bash
.venv/bin/python -m pytest -q
```

## Ground rules

- **Standard library only.** The zero-dependency property is a
  feature. If a change seems to need a package, it probably needs a
  different design.
- **Never corrupt a subtitle file.** The transform may only rewrite
  the two timestamps on a timing line. If you touch the parsing code,
  add a test proving the rest of the file survives byte-for-byte.
- **Real files are messy.** CRLF endings, GBK encoding, missing final
  newlines, cue settings — the test suite covers the cases we know
  about. Found a new flavour of mess in the wild? A test case with a
  minimal sample is the best possible bug report.
- **Timestamps are integers.** All math lands on whole milliseconds;
  rounding happens in exactly one place (`_round_ms` in `core.py`).

## Pull requests

- One change per PR, with tests for anything behavioural.
- Say what you tested with: a real file you shifted, the mode you
  used, and whether the result played in sync.
- Update both READMEs (English and Chinese) when behaviour changes,
  and add a CHANGELOG entry under "Unreleased".

## Reporting bugs

Open an issue with the command you ran, the warning or error you
got, and — if you can — the smallest `.srt` snippet that reproduces
it. The first ten lines of a file are usually enough; please don't
upload full subtitle files you don't have the rights to share.
