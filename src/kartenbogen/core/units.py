"""Length conversions. All lengths inside the app are millimetres."""

import re

MM_PER_INCH = 25.4
PT_PER_INCH = 72.0

_NUMBER = re.compile(r"\d+(?:[.,]\d*)?|[.,]\d+")


def mm_to_px(mm: float, dpi: float) -> float:
    return mm / MM_PER_INCH * dpi


def px_to_mm(px: float, dpi: float) -> float:
    return px / dpi * MM_PER_INCH


def mm_to_pt(mm: float) -> float:
    return mm / MM_PER_INCH * PT_PER_INCH


def parse_cm(text: str) -> float | None:
    """Read a length in cm, with comma or point, and return millimetres.

    Returns None if the text is not a positive number.
    """
    cleaned = text.strip().lower().removesuffix("cm").strip()
    if not _NUMBER.fullmatch(cleaned):
        return None
    value = round(float(cleaned.replace(",", ".")) * 10, 3)
    return value if value > 0 else None


def format_number(value: float, digits: int = 2) -> str:
    """Format a number the German way, without trailing zeros."""
    text = f"{value:.{digits}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text == "-0":
        text = "0"
    return text.replace(".", ",")


def format_cm(mm: float) -> str:
    return format_number(mm / 10)


def format_size_cm(width_mm: float, height_mm: float) -> str:
    return f"{format_cm(width_mm)} × {format_cm(height_mm)} cm"
