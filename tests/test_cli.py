from pathlib import Path

import pytest

from srt_shift.cli import main

SAMPLE = (
    "1\n"
    "00:00:10,000 --> 00:00:12,000\n"
    "First.\n"
    "\n"
    "2\n"
    "00:01:00,000 --> 00:01:03,000\n"
    "Second.\n"
)


def write(tmp_path: Path, text: str, name: str = "in.srt") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_offset_writes_default_shifted_file(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    assert main([str(src), "--offset", "-1.5"]) == 0
    out = tmp_path / "in.shifted.srt"
    text = out.read_text(encoding="utf-8")
    assert "00:00:08,500 --> 00:00:10,500" in text
    assert "00:00:58,500 --> 00:01:01,500" in text
    # The input itself is untouched.
    assert src.read_text(encoding="utf-8") == SAMPLE
    assert "2 cue(s) adjusted" in capsys.readouterr().out


def test_in_place(tmp_path):
    src = write(tmp_path, SAMPLE)
    assert main([str(src), "--offset", "2", "--in-place"]) == 0
    assert "00:00:12,000 --> 00:00:14,000" in src.read_text(encoding="utf-8")
    assert not (tmp_path / "in.shifted.srt").exists()


def test_output_option_and_overwrite_guard(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    # -o pointing back at the input is refused without --in-place.
    assert main([str(src), "--offset", "1", "-o", str(src)]) == 1
    assert "overwrite" in capsys.readouterr().err
    dest = tmp_path / "out.srt"
    assert main([str(src), "--offset", "1", "-o", str(dest)]) == 0
    assert dest.exists()


def test_anchor_mode_via_cli(tmp_path):
    src = write(tmp_path, SAMPLE)
    dest = tmp_path / "fixed.srt"
    rc = main(
        [
            str(src),
            "--anchor", "00:00:10,000", "00:00:10,000",
            "--anchor", "00:01:00,000", "00:01:05,000",
            "-o", str(dest),
        ]
    )
    assert rc == 0
    text = dest.read_text(encoding="utf-8")
    assert "00:00:10,000 --> 00:00:12,200" in text
    assert "00:01:05,000 --> 00:01:08,300" in text


def test_from_to_anchor_style(tmp_path):
    src = write(tmp_path, SAMPLE)
    dest = tmp_path / "fixed.srt"
    rc = main(
        [
            str(src),
            "--from-anchor", "00:00:10,000", "--to-anchor", "00:00:10,000",
            "--from-anchor", "00:01:00,000", "--to-anchor", "00:01:05,000",
            "-o", str(dest),
        ]
    )
    assert rc == 0
    assert "00:01:05,000" in dest.read_text(encoding="utf-8")


def test_scale_mode_via_cli(tmp_path):
    src = write(tmp_path, SAMPLE)
    dest = tmp_path / "scaled.srt"
    assert main([str(src), "--scale", "1.1", "-o", str(dest)]) == 0
    assert "00:00:11,000 --> 00:00:13,200" in dest.read_text(encoding="utf-8")


def test_no_mode_is_a_usage_error(tmp_path):
    src = write(tmp_path, SAMPLE)
    with pytest.raises(SystemExit) as excinfo:
        main([str(src)])
    assert excinfo.value.code == 2


def test_two_modes_is_a_usage_error(tmp_path):
    src = write(tmp_path, SAMPLE)
    with pytest.raises(SystemExit):
        main([str(src), "--offset", "1", "--scale", "1.1"])


def test_missing_file(tmp_path, capsys):
    assert main([str(tmp_path / "nope.srt"), "--offset", "1"]) == 1
    assert "no such file" in capsys.readouterr().err


def test_malformed_default_skips_and_warns(tmp_path, capsys):
    bad = "1\n00:00:AA,000 --> 00:00:02,000\nBroken.\n"
    src = write(tmp_path, bad)
    dest = tmp_path / "out.srt"
    assert main([str(src), "--offset", "1", "-o", str(dest)]) == 0
    assert "line 2" in capsys.readouterr().err
    assert dest.read_text(encoding="utf-8") == bad  # line left as-is


def test_malformed_strict_fails_and_writes_nothing(tmp_path, capsys):
    bad = "1\n00:00:AA,000 --> 00:00:02,000\nBroken.\n"
    src = write(tmp_path, bad)
    dest = tmp_path / "out.srt"
    assert main([str(src), "--offset", "1", "-o", str(dest), "--strict"]) == 2
    assert not dest.exists()
    assert "nothing was written" in capsys.readouterr().err


def test_clamp_warning(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    dest = tmp_path / "out.srt"
    assert main([str(src), "--offset", "-30", "-o", str(dest)]) == 0
    assert "clamped" in capsys.readouterr().err
    assert "00:00:00,000 --> 00:00:00,000" in dest.read_text(encoding="utf-8")


def test_gbk_file_end_to_end(tmp_path):
    text = "1\n00:00:01,000 --> 00:00:03,000\n你好，世界。\n"
    src = tmp_path / "cn.srt"
    src.write_bytes(text.encode("gbk"))
    assert main([str(src), "--offset", "1"]) == 0
    out = tmp_path / "cn.shifted.srt"
    result = out.read_bytes().decode("gb18030")
    assert "00:00:02,000 --> 00:00:04,000" in result
    assert "你好，世界。" in result


def test_encoding_conversion_flag(tmp_path):
    text = "1\n00:00:01,000 --> 00:00:03,000\n你好。\n"
    src = tmp_path / "cn.srt"
    src.write_bytes(text.encode("gbk"))
    dest = tmp_path / "utf8.srt"
    rc = main([str(src), "--offset", "0", "-o", str(dest), "--encoding", "utf-8"])
    assert rc == 0
    assert dest.read_bytes().decode("utf-8").startswith("1\n")
