"""Built-in card and paper sizes."""

from kartenbogen.core.models import CardFormat, PaperFormat

PAPER_FORMATS = (
    PaperFormat(id="a4", name="A4", width_mm=210, height_mm=297),
    PaperFormat(id="a3", name="A3", width_mm=297, height_mm=420),
    PaperFormat(id="sra3", name="SRA3", width_mm=320, height_mm=450),
)

CUSTOM_FOLDER = "weitere"


def default_card_formats() -> list[CardFormat]:
    return [
        CardFormat(
            id="postcard-150x100",
            name="Postkarte",
            width_mm=150,
            height_mm=100,
            folder="postkarten",
        ),
        CardFormat(
            id="postcard-a6",
            name="Postkarte A6",
            width_mm=148,
            height_mm=105,
            folder="postkarten",
        ),
        CardFormat(
            id="bookmark-200x55",
            name="Lesezeichen",
            width_mm=200,
            height_mm=55,
            folder="lesezeichen",
        ),
    ]


def paper_for_size(width_mm: float, height_mm: float) -> PaperFormat | None:
    """Return the built-in paper with this size, in either orientation."""
    short, long = sorted((width_mm, height_mm))
    for paper in PAPER_FORMATS:
        if abs(paper.width_mm - short) < 0.05 and abs(paper.height_mm - long) < 0.05:
            return paper
    return None


def find_format(formats: list[CardFormat], width_mm: float, height_mm: float) -> CardFormat | None:
    """Return the format with this size, in either orientation."""
    short, long = sorted((width_mm, height_mm))
    for item in formats:
        a, b = sorted((item.width_mm, item.height_mm))
        if abs(a - short) < 0.05 and abs(b - long) < 0.05:
            return item
    return None
