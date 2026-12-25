import pytest

from kartenbogen.core import units


@pytest.mark.parametrize(
    ("text", "expected"),
    [("9,5", 95), ("9.5", 95), (" 15 cm", 150), ("14,8", 148), (",5", 5), ("7,", 70)],
)
def test_parse_cm_accepts_comma_and_point(text, expected):
    assert units.parse_cm(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["", "abc", "0", "-3", "1,2,3", "1e3", "inf"])
def test_parse_cm_rejects_other_text(text):
    assert units.parse_cm(text) is None


def test_format_size():
    assert units.format_size_cm(297, 420) == "29,7 × 42 cm"
    assert units.format_number(100) == "100"
    assert units.format_number(-0.001, 1) == "0"


def test_postcard_at_300_dpi():
    assert round(units.mm_to_px(150, 300)) == 1772
    assert units.px_to_mm(units.mm_to_px(100, 300), 300) == pytest.approx(100)
