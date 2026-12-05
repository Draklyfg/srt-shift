from srt_shift.core import decode_subtitle, encode_as

CHINESE = "1\n00:00:01,000 --> 00:00:03,000\n你好，世界。\n"


def test_utf8_without_bom():
    decoded = decode_subtitle(CHINESE.encode("utf-8"))
    assert decoded.text == CHINESE
    assert decoded.codec == "utf-8"
    assert decoded.bom == b""
    assert encode_as(decoded, None) == CHINESE.encode("utf-8")


def test_utf8_with_bom_round_trip():
    raw = b"\xef\xbb\xbf" + CHINESE.encode("utf-8")
    decoded = decode_subtitle(raw)
    assert decoded.text == CHINESE
    assert encode_as(decoded, None) == raw  # BOM written back


def test_gbk_input_round_trip():
    raw = CHINESE.encode("gbk")
    decoded = decode_subtitle(raw)
    assert decoded.text == CHINESE
    assert decoded.codec == "gb18030"  # superset of GBK
    # Same bytes come back out for GBK-representable text.
    assert encode_as(decoded, None) == raw


def test_gb18030_only_characters():
    # U+3400 is encodable in GB18030 but not in GBK.
    text = "1\n00:00:01,000 --> 00:00:02,000\n㐀\n"
    decoded = decode_subtitle(text.encode("gb18030"))
    assert decoded.text == text
    assert encode_as(decoded, None) == text.encode("gb18030")


def test_utf16_bom_input():
    raw = b"\xff\xfe" + CHINESE.encode("utf-16-le")
    decoded = decode_subtitle(raw)
    assert decoded.text == CHINESE
    assert encode_as(decoded, None) == raw


def test_convert_gbk_to_utf8():
    decoded = decode_subtitle(CHINESE.encode("gbk"))
    assert encode_as(decoded, "utf-8") == CHINESE.encode("utf-8")
    assert encode_as(decoded, "utf-8-sig") == (
        b"\xef\xbb\xbf" + CHINESE.encode("utf-8")
    )


def test_undecodable_bytes_raise():
    import pytest

    with pytest.raises(ValueError):
        decode_subtitle(b"\xff\xff\xff\x01\x02binary\xff")
