"""Lines that show where to cut, in millimetres."""

from kartenbogen.core.models import MarkStyle
from kartenbogen.layout.pack import EPS, Rect, SheetLayout

MARK_LENGTH = 4.0
MARK_OFFSET = 0.5  # keeps ink away from the finished card
MIN_LENGTH = 0.4
MIN_ROOM = 2.5

Line = tuple[float, float, float, float]  # x1, y1, x2, y2


def mark_lines(sheet: SheetLayout, style: MarkStyle) -> list[Line]:
    return corner_marks(sheet) if style is MarkStyle.CORNERS else cut_lines(sheet)


def corner_marks(sheet: SheetLayout) -> list[Line]:
    """Short lines that point at the corners. They never cross a card."""
    taken = [p.rect.grown(sheet.bleed) for p in sheet.placements]
    start = sheet.bleed + MARK_OFFSET
    lines: set[Line] = set()
    for placement in sheet.placements:
        r = placement.rect
        for y in (r.y, r.bottom):
            _add(lines, _reach(taken, r.x - start, y, -1, 0, sheet))
            _add(lines, _reach(taken, r.right + start, y, 1, 0, sheet))
        for x in (r.x, r.right):
            _add(lines, _reach(taken, x, r.y - start, 0, -1, sheet))
            _add(lines, _reach(taken, x, r.bottom + start, 0, 1, sheet))
    return sorted(lines)


def cut_lines(sheet: SheetLayout) -> list[Line]:
    """The outline of every card, each shared edge only once."""
    lines: set[Line] = set()
    for placement in sheet.placements:
        r = placement.rect
        for line in (
            (r.x, r.y, r.right, r.y),
            (r.x, r.bottom, r.right, r.bottom),
            (r.x, r.y, r.x, r.bottom),
            (r.right, r.y, r.right, r.bottom),
        ):
            lines.add(tuple(round(v, 3) for v in line))
    return sorted(lines)


def marks_have_room(sheet: SheetLayout) -> bool:
    """Whether corner marks around the block fit on the paper."""
    boxes = [p.rect.grown(sheet.bleed) for p in sheet.placements]
    if not boxes:
        return True
    room = min(
        min(b.x for b in boxes),
        min(b.y for b in boxes),
        sheet.paper_width - max(b.right for b in boxes),
        sheet.paper_height - max(b.bottom for b in boxes),
    )
    return room >= MIN_ROOM - EPS


def _reach(
    taken: list[Rect], x: float, y: float, dx: int, dy: int, sheet: SheetLayout
) -> Line | None:
    """Longest line from a point, stopped by cards and the paper edge."""
    length = MARK_LENGTH
    if dx:
        length = min(length, x if dx < 0 else sheet.paper_width - x)
    else:
        length = min(length, y if dy < 0 else sheet.paper_height - y)
    for r in taken:
        if dx and r.y + EPS < y < r.bottom - EPS:
            distance = x - r.right if dx < 0 else r.x - x
            behind = r.right <= x + MARK_OFFSET + EPS if dx < 0 else r.x >= x - MARK_OFFSET - EPS
        elif dy and r.x + EPS < x < r.right - EPS:
            distance = y - r.bottom if dy < 0 else r.y - y
            behind = r.bottom <= y + MARK_OFFSET + EPS if dy < 0 else r.y >= y - MARK_OFFSET - EPS
        else:
            continue
        if behind:
            length = min(length, distance)
    if length < MIN_LENGTH:
        return None
    end_x, end_y = x + dx * length, y + dy * length
    return (min(x, end_x), min(y, end_y), max(x, end_x), max(y, end_y))


def _add(lines: set[Line], line: Line | None) -> None:
    if line:
        lines.add(tuple(round(v, 3) for v in line))
