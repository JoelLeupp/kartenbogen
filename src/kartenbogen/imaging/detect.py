"""Find cards on a scanned page.

White cards on a white scanner lid only show a thin shadow along the top edge.
The main method looks for this line. Cards on a dark background and fully
painted cards are found by their area. Detection only suggests frames: what is
doubtful is marked as not certain.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from kartenbogen.core.geometry import corners, make_frame
from kartenbogen.core.models import CardFormat, Frame
from kartenbogen.imaging.load import PageImage

DPI = 300  # working resolution
MM = DPI / 25.4
WIDTH_TOLERANCE = 0.04
AREA_TOLERANCE = 0.03
MIN_FILL = 0.8  # share of the line that must be visible
MIN_FILL_SHORT = 0.92  # stricter for cards that stand upright on the scan
EDGE_PX = 9  # ignore the dark frame around the scan
MAX_ANGLE_DEG = 3.0
STRIP_PX = 40
MIN_INK = 0.01


@dataclass
class _Line:
    y: float  # at x = 0
    slope: float
    x0: int
    x1: int
    card_format: CardFormat
    landscape: bool
    fill: float


def detect_cards(page: PageImage, formats: list[CardFormat]) -> list[Frame]:
    """Suggest frames, sorted from top to bottom."""
    if not formats:
        return []
    scale = DPI / page.dpi
    small = page.pixels
    if abs(scale - 1) > 0.005:
        method = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
        small = cv2.resize(small, None, fx=scale, fy=scale, interpolation=method)
    gray = cv2.cvtColor(small, cv2.COLOR_RGB2GRAY)
    if min(gray.shape) < 200:
        return []

    if _background_is_dark(gray):
        frames = _find_areas(gray > _background_level(gray) + 50, formats, certain=True)
    else:
        frames = _find_by_top_edge(gray, formats)
        ink = _ink_mask(small, gray)
        frames += _find_unseen(frames, ink, formats, gray.shape)
        closed = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        frames = _without_overlaps(frames + _find_areas(closed > 0, formats, certain=False))

    for frame in frames:
        frame.center_px = (frame.center_px[0] / scale, frame.center_px[1] / scale)
        frame.size_px = (frame.size_px[0] / scale, frame.size_px[1] / scale)
    return sorted(frames, key=lambda f: (f.center_px[1], f.center_px[0]))


# Top edge ---------------------------------------------------------------


def _ridge_mask(gray: np.ndarray) -> np.ndarray:
    """Mark pixels darker than the pixels 7 px above and 7 px below."""
    padded = cv2.copyMakeBorder(gray, 10, 10, 0, 0, cv2.BORDER_CONSTANT, value=253)
    smooth = cv2.blur(padded.astype(np.float32), (5, 1))
    around = np.minimum(np.roll(smooth, 7, 0), np.roll(smooth, -7, 0))
    mask = (around - smooth > 1.2).astype(np.uint8)[10:-10]
    mask[:EDGE_PX] = 0
    mask[-EDGE_PX:] = 0
    return cv2.dilate(mask, np.ones((3, 1), np.uint8))


def _slope_scores(mask: np.ndarray, slopes: np.ndarray) -> np.ndarray:
    """Count marked pixels along lines, for each slope and start height.

    The page is split into narrow strips, so a sloped line becomes a shift per
    strip instead of a transformation of the whole image.
    """
    height, width = mask.shape
    count = width // STRIP_PX
    strips = mask[:, : count * STRIP_PX].reshape(height, count, STRIP_PX)
    profile = strips.sum(2, dtype=np.uint16).T.astype(np.float32)
    centers = (np.arange(count) + 0.5) * STRIP_PX
    pad = math.ceil(np.abs(slopes).max() * width) + 1
    padded = np.pad(profile, ((0, 0), (pad, pad)))
    scores = np.zeros((len(slopes), height), np.float32)
    # One step per strip for all slopes: few large operations keep the window
    # responsive while this runs in a worker thread.
    for strip, center in enumerate(centers):
        starts = pad + np.round(slopes * center).astype(int)
        scores += np.lib.stride_tricks.sliding_window_view(padded[strip], height)[starts]
    return scores


def _find_by_top_edge(gray: np.ndarray, formats: list[CardFormat]) -> list[Frame]:
    mask = _ridge_mask(gray)
    height, width = mask.shape
    limit = math.tan(math.radians(MAX_ANGLE_DEG))
    slopes = np.arange(-limit, limit, 2 / width)
    scores = _slope_scores(mask, slopes)
    shortest = min(min(f.width_mm, f.height_mm) for f in formats) * MM
    threshold = 0.7 * shortest

    lines: list[_Line] = []
    xs = np.arange(width)
    for _ in range(80):
        i, y = np.unravel_index(scores.argmax(), scores.shape)
        if scores[i, y] < threshold:
            break
        rows = np.round(y + slopes[i] * xs).astype(int)
        inside = (rows >= 0) & (rows < height)
        row = np.zeros(width, np.float32)
        row[inside] = mask[rows[inside], xs[inside]]
        lines += _match_line(row, float(y), float(slopes[i]), formats)
        scores[:, max(0, y - 30) : y + 30] = 0

    return _select_lines(lines)


def _match_line(row: np.ndarray, y: float, slope: float, formats: list[CardFormat]) -> list[_Line]:
    visible = cv2.blur(row[None], (61, 1), borderType=cv2.BORDER_CONSTANT)[0] > 0.5
    edges = np.flatnonzero(np.diff(np.concatenate(([0], visible.astype(np.int8), [0]))))
    runs = edges.reshape(-1, 2)
    if not len(runs):
        return []
    # The whole line first: gaps are normal where the painting touches the edge.
    candidates = [(int(runs[0][0]), int(runs[-1][1]) - 1)]
    if len(runs) > 1:
        candidates += [(int(a), int(b) - 1) for a, b in runs]
    found = []
    for x0, x1 in candidates:
        best = _match_length((x1 - x0) / MM, formats)
        if not best:
            continue
        card_format, landscape = best
        fill = float(row[x0:x1].mean())
        if fill > (MIN_FILL if landscape else MIN_FILL_SHORT):
            found.append(_Line(y, slope, x0, x1, card_format, landscape, fill))
            if (x0, x1) == candidates[0]:
                break
    return found


def _match_length(length_mm: float, formats: list[CardFormat]) -> tuple[CardFormat, bool] | None:
    options = [(abs(length_mm / f.width_mm - 1), f, True) for f in formats]
    options += [(abs(length_mm / f.height_mm - 1), f, False) for f in formats]
    deviation, card_format, landscape = min(options, key=lambda option: option[0])
    return (card_format, landscape) if deviation < WIDTH_TOLERANCE else None


def _select_lines(lines: list[_Line]) -> list[Frame]:
    """Turn lines into frames. Long edges win over short ones, then the clearest."""
    frames = []
    for line in sorted(lines, key=lambda x: (not x.landscape, -x.fill)):
        middle = (line.x0 + line.x1) / 2
        size = (line.card_format.width_mm, line.card_format.height_mm)
        half = (size[1] if line.landscape else size[0]) * MM / 2
        angle = math.atan(line.slope)
        center = (
            middle - math.sin(angle) * half,
            line.y + line.slope * middle + math.cos(angle) * half,
        )
        frames.append(
            make_frame(
                line.card_format,
                center,
                DPI,
                line.landscape,
                math.degrees(angle),
                certain=line.landscape,
            )
        )
    return _without_overlaps(frames)


# Cards without a visible top edge ---------------------------------------


def _ink_mask(rgb: np.ndarray, gray: np.ndarray) -> np.ndarray:
    """Mark painted pixels: dark or colorful."""
    colorfulness = rgb.max(2).astype(np.int16) - rgb.min(2)
    mask = ((gray < 200) | (colorfulness > 30)).astype(np.uint8)
    mask[:EDGE_PX] = mask[-EDGE_PX:] = 0
    mask[:, :EDGE_PX] = mask[:, -EDGE_PX:] = 0
    return mask


def _find_unseen(
    frames: list[Frame], ink: np.ndarray, formats: list[CardFormat], shape: tuple[int, int]
) -> list[Frame]:
    """Suggest cards in a stack where paint shows but no edge was found.

    This happens when a card touches the edge of the scanner glass.
    """
    stack = sorted((f for f in frames if f.certain), key=lambda f: f.center_px[1])
    if not stack:
        return []
    height, width = shape
    by_id = {f.id: f for f in formats}
    spacing = 3 * MM
    pitches = [
        b.center_px[1] - a.center_px[1]
        for a, b in zip(stack, stack[1:], strict=False)
        if a.format_id == b.format_id and b.center_px[1] - a.center_px[1] < 1.4 * a.size_px[1]
    ]
    card_height = stack[0].size_px[1]
    pitch = float(np.median(pitches)) if pitches else card_height + spacing

    found: list[Frame] = []

    def look(x: float, y: float, reference: Frame) -> None:
        half = reference.size_px[1] / 2
        y = min(max(y, half), height - half)
        candidate = make_frame(by_id[reference.format_id], (x, y), DPI, certain=False)
        left = max(0, round(x - reference.size_px[0] / 2))
        right = min(width, round(x + reference.size_px[0] / 2))
        area = ink[round(y - half) : round(y + half), left:right]
        free = all(_overlap(candidate, other) < 0.1 for other in [*frames, *found])
        if free and area.size and area.mean() > MIN_INK:
            found.append(candidate)

    first, last = stack[0], stack[-1]
    look(first.center_px[0], first.center_px[1] - pitch, first)
    for above, below in zip(stack, stack[1:], strict=False):
        if below.center_px[1] - above.center_px[1] > 1.8 * above.size_px[1]:
            look(above.center_px[0], above.center_px[1] + pitch, above)
    look(last.center_px[0], last.center_px[1] + pitch, last)
    return found


def _background_level(gray: np.ndarray) -> float:
    e = EDGE_PX
    border = (gray[e : e + 20], gray[-e - 20 : -e], gray[:, e : e + 20].T, gray[:, -e - 20 : -e].T)
    return float(np.median(np.concatenate([part.ravel() for part in border])))


def _background_is_dark(gray: np.ndarray) -> bool:
    return _background_level(gray) < 110


def _find_areas(mask: np.ndarray, formats: list[CardFormat], certain: bool) -> list[Frame]:
    """Find areas whose length and width both fit a format."""
    image = mask.astype(np.uint8)
    image[:EDGE_PX] = image[-EDGE_PX:] = 0
    image[:, :EDGE_PX] = image[:, -EDGE_PX:] = 0
    outlines, _ = cv2.findContours(image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    frames = []
    for outline in outlines:
        center, (width, height), angle = cv2.minAreaRect(outline)
        if min(width, height) < 20 * MM:
            continue
        # OpenCV may describe the same rectangle turned by 90 degrees.
        while angle > 45:
            angle, width, height = angle - 90, height, width
        while angle <= -45:
            angle, width, height = angle + 90, height, width
        landscape = width >= height
        long, short = max(width, height) / MM, min(width, height) / MM
        options = [
            (max(abs(long / f.width_mm - 1), abs(short / f.height_mm - 1)), f) for f in formats
        ]
        deviation, card_format = min(options, key=lambda option: option[0])
        if deviation < AREA_TOLERANCE:
            middle = (center[0] + 0.5, center[1] + 0.5)
            frames.append(make_frame(card_format, middle, DPI, landscape, angle, certain))
    return _without_overlaps(frames)


def _overlap(a: Frame, b: Frame) -> float:
    """Shared area as a share of the smaller frame."""
    first = np.array(corners(a), np.float32)
    second = np.array(corners(b), np.float32)
    shared, _ = cv2.intersectConvexConvex(first, second)
    smaller = min(a.size_px[0] * a.size_px[1], b.size_px[0] * b.size_px[1])
    return shared / smaller


def _without_overlaps(frames: list[Frame]) -> list[Frame]:
    kept: list[Frame] = []
    for frame in frames:
        if all(_overlap(frame, other) < 0.1 for other in kept):
            kept.append(frame)
    return kept
