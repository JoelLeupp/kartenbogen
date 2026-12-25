"""Place cards on sheets so that a guillotine cutter can separate them.

Every cut runs straight through the sheet or through a piece that was already
cut off. The search is exact for the usual numbers of card sizes: for each
piece of paper it keeps all useful combinations of card counts.
"""

import time
from bisect import bisect_right
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field

from kartenbogen.core.models import SheetSettings

UNIT = 100  # the search uses whole hundredths of a millimetre
MAX_PATTERNS = 60
MAX_FRONT = 24
COARSE_PATTERNS = 12
COARSE_FRONT = 6
TIME_LIMIT_S = 1.0
MAX_SHEETS = 100
EPS = 1e-6


@dataclass(frozen=True)
class SheetItem:
    """A card to place. `count` is ignored when the sheet is filled."""

    key: str
    width_mm: float
    height_mm: float
    count: int = 1

    @property
    def size(self) -> tuple[float, float]:
        return (max(self.width_mm, self.height_mm), min(self.width_mm, self.height_mm))


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.x + self.width

    @property
    def bottom(self) -> float:
        return self.y + self.height

    def grown(self, by: float) -> "Rect":
        return Rect(self.x - by, self.y - by, self.width + 2 * by, self.height + 2 * by)

    def moved(self, dx: float, dy: float) -> "Rect":
        return Rect(self.x + dx, self.y + dy, self.width, self.height)


@dataclass(frozen=True)
class Placement:
    key: str
    rect: Rect  # finished card, without bleed


@dataclass(frozen=True)
class Cut:
    """A straight cut at x (vertical) or y (horizontal) = position."""

    vertical: bool
    position: float
    start: float
    end: float


@dataclass
class SheetLayout:
    paper_width: float
    paper_height: float
    bleed: float
    placements: list[Placement]
    cuts: list[Cut]

    @property
    def used_share(self) -> float:
        area = sum(p.rect.width * p.rect.height for p in self.placements)
        return area / (self.paper_width * self.paper_height)

    @property
    def counts(self) -> Counter[str]:
        return Counter(p.key for p in self.placements)


@dataclass
class LayoutResult:
    sheets: list[SheetLayout] = field(default_factory=list)
    too_large: list[str] = field(default_factory=list)

    @property
    def counts(self) -> Counter[str]:
        return sum((sheet.counts for sheet in self.sheets), Counter())


# Search -----------------------------------------------------------------

Counts = tuple[int, ...]


@dataclass(frozen=True)
class _Slot:
    kind: int
    width: int
    height: int


@dataclass(frozen=True)
class _Split:
    vertical: bool
    offset: int
    first: "_Slot | _Split"
    second: "_Slot | _Split"


_Tree = _Slot | _Split


class _TimeUpError(Exception):
    """The exact search takes too long."""


class _Search:
    """Finds the combinations of cards that fit into a rectangle."""

    def __init__(
        self, sizes: list[tuple[int, int]], width: int, height: int, coarse: bool = False
    ) -> None:
        self.max_patterns = COARSE_PATTERNS if coarse else MAX_PATTERNS
        self.max_front = COARSE_FRONT if coarse else MAX_FRONT
        self.sizes = sizes
        self.areas = [a * b for a, b in sizes]
        self.zero: Counts = (0,) * len(sizes)
        sides = sorted({side for size in sizes for side in size})
        self.x_patterns = self._patterns(sides, width)
        self.y_patterns = self._patterns(sides, height)
        self.deadline = float("inf") if coarse else time.monotonic() + TIME_LIMIT_S
        self.memo: dict[tuple[int, int], dict[Counts, _Tree | None]] = {}

    def _patterns(self, sides: list[int], limit: int) -> list[int]:
        """Positions that cards can reach when they stand edge to edge."""
        sums = {0}
        for side in sides:
            for value in sorted(sums):
                reach = value + side
                while reach <= limit and reach not in sums:
                    sums.add(reach)
                    reach += side
        if len(sums) > self.max_patterns:
            sums = {n * side for side in sides for n in range(limit // side + 1)}
        ordered = sorted(sums)
        if len(ordered) > self.max_patterns:
            # Single cards and long rows matter most, the middle can be thinned out.
            step = len(ordered) / self.max_patterns
            chosen = {ordered[int(i * step)] for i in range(self.max_patterns)}
            ordered = sorted(chosen | {0, ordered[-1]} | {s for s in sides if s <= limit})
        return ordered

    def fronts(self, width: int, height: int) -> dict[Counts, _Tree | None]:
        """All combinations that are not worse than another one."""
        width = self.x_patterns[bisect_right(self.x_patterns, width) - 1]
        height = self.y_patterns[bisect_right(self.y_patterns, height) - 1]
        key = (width, height)
        if key in self.memo:
            return self.memo[key]
        if time.monotonic() > self.deadline:
            raise _TimeUpError
        found: dict[Counts, _Tree | None] = {self.zero: None}
        for kind, (a, b) in enumerate(self.sizes):
            single = tuple(int(i == kind) for i in range(len(self.sizes)))
            for w, h in ((a, b), (b, a)):
                if w <= width and h <= height and single not in found:
                    found[single] = _Slot(kind, w, h)
        if len(found) > 1:
            for vertical, patterns, length in (
                (True, self.x_patterns, width),
                (False, self.y_patterns, height),
            ):
                for offset in patterns[1:]:
                    if offset > length // 2:
                        break
                    if vertical:
                        first = self.fronts(offset, height)
                        second = self.fronts(width - offset, height)
                    else:
                        first = self.fronts(width, offset)
                        second = self.fronts(width, height - offset)
                    self._combine(found, first, second, vertical, offset)
        result = self._reduce(found)
        self.memo[key] = result
        return result

    def _combine(self, found, first, second, vertical, offset) -> None:
        for counts_a, tree_a in first.items():
            for counts_b, tree_b in second.items():
                counts = tuple(map(int.__add__, counts_a, counts_b))
                if counts in found:
                    continue
                if tree_a is None or tree_b is None:
                    # Nothing on one side: keep the tree of the other side.
                    found[counts] = tree_a or tree_b
                else:
                    found[counts] = _Split(vertical, offset, tree_a, tree_b)

    def _area(self, counts: Counts) -> int:
        return sum(n * area for n, area in zip(counts, self.areas, strict=True))

    def _reduce(self, found: dict[Counts, _Tree | None]) -> dict[Counts, _Tree | None]:
        ranked = sorted(found, key=self._area, reverse=True)
        kept: list[Counts] = []
        for counts in ranked:
            if not any(all(map(int.__ge__, other, counts)) for other in kept):
                kept.append(counts)
        if len(kept) > self.max_front:
            # Keep dense combinations and also those with many different cards.
            half = self.max_front // 2
            mixed = sorted(kept[half:], key=lambda c: -sum(1 for n in c if n))
            kept = kept[:half] + mixed[:half]
        return {counts: found[counts] for counts in kept}


# Result -----------------------------------------------------------------


@dataclass(frozen=True)
class _Placed:
    """Tree with positions in mm. Empty slots are already removed."""

    box: Rect
    placement: Placement | None = None
    vertical: bool = False
    first: "_Placed | None" = None
    second: "_Placed | None" = None

    def leaves(self) -> Iterator[Placement]:
        if self.placement:
            yield self.placement
        for child in (self.first, self.second):
            if child:
                yield from child.leaves()


class _Builder:
    def __init__(self, keys: list[list[str]], spacing: float, dx: float, dy: float) -> None:
        self.keys = keys
        self.spacing = spacing
        self.dx, self.dy = dx, dy

    def build(self, tree: _Tree, x: int = 0, y: int = 0) -> _Placed | None:
        if isinstance(tree, _Slot):
            if not self.keys[tree.kind]:
                return None
            rect = Rect(
                x / UNIT + self.dx,
                y / UNIT + self.dy,
                tree.width / UNIT - self.spacing,
                tree.height / UNIT - self.spacing,
            )
            return _Placed(rect, Placement(self.keys[tree.kind].pop(0), rect))
        first = self.build(tree.first, x, y)
        dx, dy = (tree.offset, 0) if tree.vertical else (0, tree.offset)
        second = self.build(tree.second, x + dx, y + dy)
        if first is None or second is None:
            return first or second
        left, top = min(first.box.x, second.box.x), min(first.box.y, second.box.y)
        right = max(first.box.right, second.box.right)
        bottom = max(first.box.bottom, second.box.bottom)
        box = Rect(left, top, right - left, bottom - top)
        return _Placed(box, None, tree.vertical, first, second)


def _cuts(node: _Placed, piece: Rect) -> Iterator[Cut]:
    """Cuts in working order: trim the piece, then divide it."""
    box = node.box
    if box.x - piece.x > EPS:
        yield Cut(True, box.x, piece.y, piece.bottom)
    if piece.right - box.right > EPS:
        yield Cut(True, box.right, piece.y, piece.bottom)
    if box.y - piece.y > EPS:
        yield Cut(False, box.y, box.x, box.right)
    if piece.bottom - box.bottom > EPS:
        yield Cut(False, box.bottom, box.x, box.right)
    if node.first and node.second:
        if node.vertical:
            at = node.first.box.right
            yield Cut(True, at, box.y, box.bottom)
            yield from _cuts(node.first, Rect(box.x, box.y, at - box.x, box.height))
            yield from _cuts(node.second, Rect(at, box.y, box.right - at, box.height))
        else:
            at = node.first.box.bottom
            yield Cut(False, at, box.x, box.right)
            yield from _cuts(node.first, Rect(box.x, box.y, box.width, at - box.y))
            yield from _cuts(node.second, Rect(box.x, at, box.width, box.bottom - at))


def _share(keys: list[str], slots: int) -> list[str]:
    """Repeat the keys evenly and keep equal cards together."""
    each, rest = divmod(slots, len(keys))
    return [key for i, key in enumerate(keys) for _ in range(each + (i < rest))]


def arrange(items: list[SheetItem], settings: SheetSettings) -> LayoutResult:
    """Place cards on as many sheets as needed.

    When filling, each card is repeated as evenly as possible on one sheet. If
    the cards need several sheets, each is placed once and only the last sheet
    is filled up.
    """
    result = LayoutResult()
    # With bleed, neighbours need room for the bleed of both cards.
    spacing = max(settings.gap_mm, 2 * settings.bleed_mm)
    outer = max(settings.margin_mm, 0) + settings.bleed_mm
    usable_w = settings.paper_width_mm - 2 * outer + spacing
    usable_h = settings.paper_height_mm - 2 * outer + spacing
    # A hair of tolerance so that exact fits are not lost to rounding.
    width, height = int(usable_w * UNIT + 0.5), int(usable_h * UNIT + 0.5)

    groups: dict[tuple[float, float], list[SheetItem]] = {}
    for item in items:
        long, short = (round((side + spacing) * UNIT) for side in item.size)
        fits = long <= max(width, height) and short <= min(width, height)
        if not fits:
            result.too_large.append(item.key)
        elif settings.fill or item.count > 0:
            groups.setdefault(item.size, []).append(item)
    if not groups:
        return result

    sizes = [tuple(round((side + spacing) * UNIT) for side in size) for size in groups]
    search = _Search(sizes, width, height)
    try:
        front = search.fronts(width, height)
    except _TimeUpError:
        search = _Search(sizes, width, height, coarse=True)
        front = search.fronts(width, height)
    waiting = [
        [item.key for item in group for _ in range(1 if settings.fill else item.count)]
        for group in groups.values()
    ]

    while any(waiting) and len(result.sheets) < MAX_SHEETS:
        needed = [len(keys) for keys in waiting]
        full = [c for c in front if all(map(int.__ge__, c, needed))]
        if settings.fill and full:
            chosen = max(full, key=lambda c: _fill_score(c, needed, search))
            sheet_keys = [
                _share(keys, n) if keys else [] for keys, n in zip(waiting, chosen, strict=True)
            ]
            waiting = [[] for _ in waiting]
        else:
            chosen = max(front, key=lambda c: search._area(tuple(map(min, c, needed))))
            sheet_keys = [keys[:n] for keys, n in zip(waiting, chosen, strict=True)]
            waiting = [keys[n:] for keys, n in zip(waiting, chosen, strict=True)]
        tree = front[chosen]
        if tree is None or not any(sheet_keys):
            break
        result.sheets.append(_make_sheet(tree, sheet_keys, spacing, settings))
    return result


def _fill_score(counts: Counts, needed: list[int], search: _Search) -> tuple[int, int]:
    """First give every card the same number of copies, then use more paper."""
    copies = min(c // n for c, n in zip(counts, needed, strict=True) if n)
    used = tuple(c if n else 0 for c, n in zip(counts, needed, strict=True))
    return copies, search._area(used)


def _make_sheet(
    tree: _Tree, keys: list[list[str]], spacing: float, settings: SheetSettings
) -> SheetLayout:
    paper = Rect(0, 0, settings.paper_width_mm, settings.paper_height_mm)
    box = _Builder([list(k) for k in keys], spacing, 0, 0).build(tree).box
    dx = (paper.width - box.width) / 2 - box.x
    dy = (paper.height - box.height) / 2 - box.y
    placed = _Builder([list(k) for k in keys], spacing, dx, dy).build(tree)
    return SheetLayout(
        paper.width,
        paper.height,
        settings.bleed_mm,
        list(placed.leaves()),
        list(_cuts(placed, paper)),
    )
