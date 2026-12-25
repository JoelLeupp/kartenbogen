"""Cut a card out of a page: straighten, crop, turn."""

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms

from kartenbogen.core.geometry import effective_dpi, rotate
from kartenbogen.core.models import Frame
from kartenbogen.core.units import MM_PER_INCH

_SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def crop_card(
    pixels: np.ndarray, frame: Frame, inset_mm: float = 0.0, max_side: int | None = None
) -> np.ndarray:
    """Return the card without rotation of the scan.

    The inset removes the shadow around the card. The rest is scaled back to
    the full size, so the card keeps its format. `max_side` limits the result
    for previews.
    """
    width, height = frame.size_px
    inset = inset_mm / MM_PER_INCH * effective_dpi(frame)
    inner_w, inner_h = max(width - 2 * inset, 1), max(height - 2 * inset, 1)
    factor = min(1.0, max_side / max(width, height)) if max_side else 1.0
    out_w, out_h = max(1, round(width * factor)), max(1, round(height * factor))

    step_x, step_y = inner_w / out_w, inner_h / out_h
    ax, ay = rotate((step_x, 0), frame.angle_deg)
    bx, by = rotate((0, step_y), frame.angle_deg)
    # Pixel centers are at half coordinates in frame space, at whole ones in OpenCV.
    u, v = out_w / 2 - 0.5, out_h / 2 - 0.5
    cx, cy = frame.center_px[0] - 0.5, frame.center_px[1] - 0.5
    matrix = np.array([[ax, bx, cx - ax * u - bx * v], [ay, by, cy - ay * u - by * v]])
    method = cv2.INTER_LINEAR if factor < 1 else cv2.INTER_CUBIC
    result = cv2.warpAffine(
        pixels,
        matrix,
        (out_w, out_h),
        flags=method | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    return np.ascontiguousarray(np.rot90(result, -frame.quarter_turns % 4))


def card_size_mm(frame: Frame) -> tuple[float, float]:
    """Size of the finished card after the quarter turns."""
    width, height = frame.size_mm
    return (height, width) if frame.quarter_turns % 2 else (width, height)


def encode_png(pixels: np.ndarray, dpi: float) -> bytes:
    stream = io.BytesIO()
    Image.fromarray(pixels).save(
        stream, "PNG", dpi=(dpi, dpi), icc_profile=_SRGB_PROFILE, compress_level=4
    )
    return stream.getvalue()


def make_thumbnail(path: Path, max_side: int = 520) -> bytes:
    """Return a small JPEG of a card."""
    with Image.open(path) as image:
        small = image.convert("RGB")
    small.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    small.save(stream, "JPEG", quality=88)
    return stream.getvalue()
