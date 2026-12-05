"""Foolproofing: every plausible user mistake gets a plain message,
in English or Chinese, and never a traceback or a corrupted file."""

from pathlib import Path

import pytest

from srt_shift.cli import main

SAMPLE = "1\n00:00:10,000 --> 00:00:12,000\nFirst.\n"


def write(tmp_path: Path, content, name: str = "in.srt") -> Path:
    path = tmp_path / name
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    return path


def test_plain_text_file_is_not_an_srt(tmp_path, capsys):
    src = write(tmp_path, "Dear diary,\ntoday I bought milk.\n", "notes.txt")
    assert main([str(src), "--offset", "1"]) == 1
    err = capsys.readouterr().err
    assert "does not look like an SRT" in err
    assert not (tmp_path / "notes.shifted.txt").exists()


def test_binary_file_rejected_plainly(tmp_path, capsys):
    src = write(tmp_path, b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x01")
    assert main([str(src), "--offset", "1"]) == 1
    assert "binary" in capsys.readouterr().err


def test_empty_file_is_not_an_srt(tmp_path, capsys):
    src = write(tmp_path, "")
    assert main([str(src), "--offset", "1"]) == 1
    assert "does not look like an SRT" in capsys.readouterr().err


def test_offset_typo_needs_force(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    # 1500 seconds: the classic seconds/milliseconds mix-up.
    assert main([str(src), "--offset", "1500"]) == 2
    err = capsys.readouterr().err
    assert "--force" in err and "milliseconds" in err
    assert not (tmp_path / "in.shifted.srt").exists()
    # With --force it goes through.
    assert main([str(src), "--offset", "1500", "--force"]) == 0
    assert "00:25:10,000" in (tmp_path / "in.shifted.srt").read_text()


def test_offset_at_the_limit_is_fine(tmp_path):
    src = write(tmp_path, SAMPLE)
    assert main([str(src), "--offset", "600"]) == 0
    assert main([str(src), "--offset", "-600", "--in-place"]) == 0


def test_nan_and_infinite_offsets_rejected(tmp_path):
    src = write(tmp_path, SAMPLE)
    for bad in ("nan", "inf", "-inf"):
        with pytest.raises(SystemExit):
            main([str(src), "--offset", bad])


def test_absurd_scales_rejected(tmp_path):
    src = write(tmp_path, SAMPLE)
    for bad in ("0", "-1", "25", "nan"):
        with pytest.raises(SystemExit):
            main([str(src), "--scale", bad])


def test_identical_anchors_explained(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    with pytest.raises(SystemExit):
        main(
            [
                str(src),
                "--anchor", "00:00:10,000", "00:00:11,000",
                "--anchor", "00:00:10,000", "00:00:12,000",
            ]
        )
    assert "same time" in capsys.readouterr().err


def test_backwards_anchors_explained(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    with pytest.raises(SystemExit):
        main(
            [
                str(src),
                "--anchor", "00:00:10,000", "00:01:00,000",
                "--anchor", "00:01:00,000", "00:00:10,000",
            ]
        )
    assert "backwards" in capsys.readouterr().err


def test_anchors_given_in_reverse_order_still_work(tmp_path):
    # Listing the later anchor first is not a mistake — the line
    # through the two points is the same.
    text = (
        "1\n00:00:10,000 --> 00:00:12,000\nA.\n\n"
        "2\n00:01:00,000 --> 00:01:03,000\nB.\n"
    )
    src = write(tmp_path, text)
    dest = tmp_path / "out.srt"
    rc = main(
        [
            str(src),
            "--anchor", "00:01:00,000", "00:01:05,000",
            "--anchor", "00:00:10,000", "00:00:10,000",
            "-o", str(dest),
        ]
    )
    assert rc == 0
    assert "00:01:05,000" in dest.read_text(encoding="utf-8")


def test_bad_anchor_timestamp_explained(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    with pytest.raises(SystemExit):
        main(
            [
                str(src),
                "--anchor", "a minute in", "00:00:11,000",
                "--anchor", "00:01:00,000", "00:01:05,000",
            ]
        )
    assert "not a valid timestamp" in capsys.readouterr().err


def test_utf16_file_shifted_end_to_end(tmp_path):
    text = "1\n00:00:01,000 --> 00:00:03,000\nHello.\n"
    src = write(tmp_path, b"\xff\xfe" + text.encode("utf-16-le"))
    assert main([str(src), "--offset", "1"]) == 0
    out = (tmp_path / "in.shifted.srt").read_bytes()
    assert out.startswith(b"\xff\xfe")  # still UTF-16 with BOM
    assert "00:00:02,000 --> 00:00:04,000" in out.decode("utf-16")


def test_clamp_warning_counts_cues_not_timestamps(tmp_path, capsys):
    text = (
        "1\n00:00:01,000 --> 00:00:02,000\nA.\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nB.\n\n"
        "3\n00:01:00,000 --> 00:01:02,000\nC.\n"
    )
    src = write(tmp_path, text)
    dest = tmp_path / "out.srt"
    assert main([str(src), "--offset", "-30", "-o", str(dest)]) == 0
    err = capsys.readouterr().err
    assert "2 cue(s)" in err and "clamped" in err


def test_unwritable_output_path_is_a_plain_error(tmp_path, capsys):
    src = write(tmp_path, SAMPLE)
    dest = tmp_path / "no-such-dir" / "out.srt"
    assert main([str(src), "--offset", "1", "-o", str(dest)]) == 1
    assert "could not write" in capsys.readouterr().err


def test_gbk_encode_failure_is_a_plain_error(tmp_path, capsys):
    # Emoji cannot be encoded in GBK; the tool must say so, not crash.
    text = "1\n00:00:01,000 --> 00:00:03,000\nHello 🎬\n"
    src = write(tmp_path, text)
    dest = tmp_path / "out.srt"
    rc = main([str(src), "--offset", "1", "-o", str(dest), "--encoding", "gbk"])
    assert rc == 1
    assert "utf-8" in capsys.readouterr().err
    assert not dest.exists()


def test_chinese_messages_with_lang_zh(tmp_path, capsys):
    src = write(tmp_path, "只是一段普通文字。\n", "notes.txt")
    assert main([str(src), "--offset", "1", "--lang", "zh"]) == 1
    assert "不是 SRT 字幕文件" in capsys.readouterr().err

    src2 = write(tmp_path, SAMPLE, "movie.srt")
    assert main([str(src2), "--offset", "1500", "--lang", "zh"]) == 2
    err = capsys.readouterr().err
    assert "毫秒" in err and "--force" in err


def test_chinese_messages_from_locale(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")
    src = write(tmp_path, SAMPLE)
    assert main([str(src), "--offset", "-30"]) == 0
    captured = capsys.readouterr()
    assert "已调整" in captured.out
    assert "钳到零点" in captured.err
