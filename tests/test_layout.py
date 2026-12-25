import itertools

import pytest

from kartenbogen.core.models import SheetSettings
from kartenbogen.layout.marks import corner_marks, cut_lines, marks_have_room
from kartenbogen.layout.pack import SheetItem, arrange

POSTCARD = SheetItem("postcard", 150, 100)
BOOKMARK = SheetItem("bookmark", 55, 200)
A4, A3, SRA3 = (210, 297), (297, 420), (320, 450)


def settings(paper=A3, margin=5, gap=2, bleed=0, fill=True):
    return SheetSettings(
        paper_width_mm=paper[0],
        paper_height_mm=paper[1],
        margin_mm=margin,
        gap_mm=gap,
        bleed_mm=bleed,
        fill=fill,
    )


def check_sheet(sheet, margin, gap):
    """No overlap, nothing in the margin, and the cuts free every card."""
    eps = 0.02
    grown = [p.rect.grown(sheet.bleed) for p in sheet.placements]
    for r in grown:
        assert r.x >= margin - eps
        assert r.y >= margin - eps
        assert r.right <= sheet.paper_width - margin + eps
        assert r.bottom <= sheet.paper_height - margin + eps
    space = max(gap - 2 * sheet.bleed, 0) - eps
    for a, b in itertools.combinations(grown, 2):
        assert (
            b.x - a.right >= space
            or a.x - b.right >= space
            or b.y - a.bottom >= space
            or a.y - b.bottom >= space
        )
    pieces = [(0, 0, sheet.paper_width, sheet.paper_height)]
    for cut in sheet.cuts:
        for i, (x0, y0, x1, y1) in enumerate(pieces):
            across = (y0, y1) if cut.vertical else (x0, x1)
            along = (x0, x1) if cut.vertical else (y0, y1)
            if (
                across == pytest.approx((cut.start, cut.end), abs=1e-4)
                and along[0] < cut.position < along[1]
            ):
                p = cut.position
                parts = (
                    [(x0, y0, p, y1), (p, y0, x1, y1)]
                    if cut.vertical
                    else [(x0, y0, x1, p), (x0, p, x1, y1)]
                )
                pieces[i : i + 1] = parts
                break
        else:
            raise AssertionError(f"{cut} does not run through a whole piece")
    for placement in sheet.placements:
        r = placement.rect
        assert any(
            piece == pytest.approx((r.x, r.y, r.right, r.bottom), abs=1e-3) for piece in pieces
        )


@pytest.mark.parametrize(
    ("card", "paper", "expected"),
    [
        (POSTCARD, A4, 3),
        (POSTCARD, A3, 6),
        (POSTCARD, SRA3, 8),
        (BOOKMARK, A4, 5),
        (BOOKMARK, A3, 10),
        (BOOKMARK, SRA3, 12),
    ],
)
def test_numbers_from_the_plan(card, paper, expected):
    for size in (paper, paper[::-1]):
        result = arrange([card], settings(size, gap=0))
        assert result.counts[card.key] == expected
        check_sheet(result.sheets[0], 5, 0)


def test_eight_postcards_with_bleed_on_sra3():
    sheet = arrange([POSTCARD], settings(SRA3, bleed=2, gap=0)).sheets[0]
    assert len(sheet.placements) == 8
    check_sheet(sheet, 5, 0)


@pytest.mark.parametrize("bleed", [0, 2])
def test_mixed_cards_repeat_evenly(bleed):
    cards = [SheetItem(f"p{i}", 150, 100) for i in range(2)]
    cards += [SheetItem(f"b{i}", 55, 200) for i in range(2)]
    result = arrange(cards, settings(bleed=bleed))
    assert len(result.sheets) == 1
    if not bleed:
        assert set(result.counts.values()) == {2}
        assert result.sheets[0].used_share > 0.8
    check_sheet(result.sheets[0], 5, 2)


def test_more_cards_than_one_sheet_holds():
    cards = [SheetItem(f"p{i}", 150, 100) for i in range(8)]
    result = arrange(cards, settings())
    assert [len(sheet.placements) for sheet in result.sheets] == [6, 6]
    assert set(result.counts) == {card.key for card in cards}
    for sheet in result.sheets:
        check_sheet(sheet, 5, 2)


def test_fixed_counts():
    items = [SheetItem("a", 150, 100, 7), SheetItem("b", 200, 55, 3), SheetItem("c", 90, 60, 0)]
    result = arrange(items, settings(fill=False))
    assert result.counts == {"a": 7, "b": 3}
    for sheet in result.sheets:
        check_sheet(sheet, 5, 2)


def test_many_sizes_stay_correct():
    sizes = [(150, 100), (148, 105), (55, 200), (50, 50), (90, 60), (85, 55)]
    items = [SheetItem(str(i), *size) for i, size in enumerate(sizes)]
    result = arrange(items, settings(SRA3))
    assert set(result.counts) == {str(i) for i in range(len(sizes))}
    for sheet in result.sheets:
        check_sheet(sheet, 5, 2)


def test_card_larger_than_paper():
    result = arrange([SheetItem("x", 400, 300), POSTCARD], settings(A4))
    assert result.too_large == ["x"]
    assert result.counts["postcard"] == 2


def test_no_cards():
    assert arrange([], settings()).sheets == []


@pytest.mark.parametrize(("gap", "bleed"), [(0, 0), (2, 0), (0, 2), (6, 2)])
def test_corner_marks_never_touch_a_card(gap, bleed):
    sheet = arrange([POSTCARD, BOOKMARK], settings(gap=gap, bleed=bleed)).sheets[0]
    lines = corner_marks(sheet)
    assert lines
    for x1, y1, x2, y2 in lines:
        assert min(x1, y1) >= 0
        assert x2 <= sheet.paper_width
        assert y2 <= sheet.paper_height
        for placement in sheet.placements:
            r = placement.rect.grown(sheet.bleed)
            assert not (
                x1 < r.right - 0.01 and x2 > r.x + 0.01 and y1 < r.bottom - 0.01 and y2 > r.y + 0.01
            )


def test_cut_lines_are_drawn_once():
    sheet = arrange([POSTCARD], settings(A4, gap=0)).sheets[0]
    lines = cut_lines(sheet)
    assert len(lines) == len(set(lines))


def test_warning_when_marks_have_no_room():
    assert marks_have_room(arrange([POSTCARD], settings()).sheets[0])
    tight = SheetSettings(paper_width_mm=150, paper_height_mm=100, margin_mm=0)
    assert not marks_have_room(arrange([POSTCARD], tight).sheets[0])
