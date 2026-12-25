"""Generated scans. Real artwork never belongs in this repository."""

import cv2
import numpy as np

from kartenbogen.core.geometry import corners, make_frame


def white_page(width=2480, height=3488, level=253, seed=1):
    noise = np.random.default_rng(seed).normal(0, 0.8, (height, width, 1))
    return np.clip(level + noise, 0, 255).astype(np.uint8).repeat(3, axis=2)


def paint(page, frame, seed=0):
    """Paint a few colored blobs in the middle of a card."""
    random = np.random.default_rng(seed)
    reach = min(frame.size_px) * 0.25
    for _ in range(12):
        x, y = random.uniform(-reach, reach, 2)
        center = (int(frame.center_px[0] + 2 * x), int(frame.center_px[1] + y))
        color = tuple(int(v) for v in random.integers(40, 220, 3))
        cv2.circle(page, center, int(reach / 4), color, -1, cv2.LINE_AA)


def add_white_card(page, card_format, center, dpi=300, angle=0.0, landscape=True, seed=0):
    """A white card on a white lid: only a thin shadow above the top edge."""
    frame = make_frame(card_format, center, dpi, landscape, angle)
    a, b = corners(frame)[:2]
    start, end = (tuple(round(v * 16) for v in point) for point in (a, b))
    cv2.line(page, start, end, (205, 205, 205), 2, cv2.LINE_AA, shift=4)
    paint(page, frame, seed)
    return frame


def add_card_on_dark(page, card_format, center, dpi=300, angle=0.0, landscape=True):
    frame = make_frame(card_format, center, dpi, landscape, angle)
    outline = np.round(np.array(corners(frame)) * 16).astype(np.int32)
    cv2.fillPoly(page, [outline], (250, 250, 248), cv2.LINE_AA, shift=4)
    paint(page, frame)
    return frame
