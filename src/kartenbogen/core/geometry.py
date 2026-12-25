"""Frames on a scan: creation, corners and hit tests. Pure math, no images."""

import math

from kartenbogen.core.models import CardFormat, Frame
from kartenbogen.core.units import MM_PER_INCH, mm_to_px

Point = tuple[float, float]


def rotate(point: Point, angle_deg: float) -> Point:
    """Rotate clockwise on screen, where y points down."""
    angle = math.radians(angle_deg)
    cos, sin = math.cos(angle), math.sin(angle)
    x, y = point
    return x * cos - y * sin, x * sin + y * cos


def make_frame(
    card_format: CardFormat,
    center_px: Point,
    dpi: float,
    landscape: bool = True,
    angle_deg: float = 0.0,
    certain: bool = True,
) -> Frame:
    """Place a frame with the exact size of the format."""
    size_mm = (card_format.width_mm, card_format.height_mm)
    if not landscape:
        size_mm = (size_mm[1], size_mm[0])
    return Frame(
        center_px=center_px,
        size_px=(mm_to_px(size_mm[0], dpi), mm_to_px(size_mm[1], dpi)),
        angle_deg=angle_deg,
        format_id=card_format.id,
        format_name=card_format.name,
        size_mm=size_mm,
        certain=certain,
    )


def change_format(frame: Frame, card_format: CardFormat, dpi: float, landscape: bool) -> Frame:
    """Give the frame another format. Center, angle and turns stay."""
    changed = make_frame(card_format, frame.center_px, dpi, landscape, frame.angle_deg)
    changed.id = frame.id
    changed.quarter_turns = frame.quarter_turns
    changed.card_id = frame.card_id
    return changed


def to_frame(frame: Frame, point: Point) -> Point:
    """Convert a point on the page to coordinates relative to the frame center."""
    offset = (point[0] - frame.center_px[0], point[1] - frame.center_px[1])
    return rotate(offset, -frame.angle_deg)


def corners(frame: Frame) -> list[Point]:
    """Corners in page pixels: top left, top right, bottom right, bottom left."""
    half_w, half_h = frame.size_px[0] / 2, frame.size_px[1] / 2
    cx, cy = frame.center_px
    result = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = rotate((sx * half_w, sy * half_h), frame.angle_deg)
        result.append((cx + x, cy + y))
    return result


def contains(frame: Frame, point: Point) -> bool:
    x, y = to_frame(frame, point)
    return abs(x) <= frame.size_px[0] / 2 and abs(y) <= frame.size_px[1] / 2


def resize_from_corner(frame: Frame, corner: int, point: Point, min_px: float = 40) -> None:
    """Drag a corner to a point. The opposite corner and the aspect ratio stay."""
    fixed = corners(frame)[(corner + 2) % 4]
    offset = rotate((point[0] - fixed[0], point[1] - fixed[1]), -frame.angle_deg)
    width, height = frame.size_px
    sx = 1 if corner in (1, 2) else -1
    sy = 1 if corner in (2, 3) else -1
    # Project the pointer onto the diagonal so that both directions count.
    along = (offset[0] * sx * width + offset[1] * sy * height) / (width**2 + height**2)
    factor = max(along, min_px / min(width, height))
    size = (width * factor, height * factor)
    x, y = rotate((sx * size[0] / 2, sy * size[1] / 2), frame.angle_deg)
    frame.size_px = size
    frame.center_px = (fixed[0] + x, fixed[1] + y)


def effective_dpi(frame: Frame) -> float:
    """Resolution of the card when it is printed in its format."""
    return frame.size_px[0] / frame.size_mm[0] * MM_PER_INCH
