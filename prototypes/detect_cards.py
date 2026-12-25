"""Prototype: find white cards on a white scanner lid by their top shadow line.

Usage: python detect_cards.py page1.jpg page2.jpg ...
Expects page images at 300 dpi. Reference for step 3 of PLAN.md, not app code.
Known gap: cards touching the edge of the scan are missed.
"""

import sys

import cv2
import numpy as np

DPI = 300
FORMATS_MM = {"postcard-150x100": (150, 100), "bookmark-200x55": (200, 55)}
WIDTH_TOLERANCE = 0.04
MIN_FILL = 0.8  # share of the line that must be visible
EDGE_PX = 9  # ignore the dark frame around the scan
MAX_DRIFT_PX = 30  # vertical drift across the page, about 0.7 degrees


def ridge_mask(gray):
    """Mark pixels darker than the pixels 7 px above and 7 px below."""
    padded = cv2.copyMakeBorder(gray, 10, 10, 0, 0, cv2.BORDER_CONSTANT, value=253)
    smooth = cv2.blur(padded.astype(np.float32), (5, 1))
    around = np.minimum(np.roll(smooth, 7, 0), np.roll(smooth, -7, 0))
    mask = (around - smooth > 1.2).astype(np.float32)[10:-10]
    mask[:EDGE_PX] = 0
    mask[-EDGE_PX:] = 0
    return mask


def shear(mask, drift):
    height, width = mask.shape
    matrix = np.float32([[1, 0, 0], [-drift / width, 1, 0]])
    moved = cv2.warpAffine(mask, matrix, (width, height), flags=cv2.INTER_NEAREST)
    return cv2.dilate(moved, np.ones((3, 1)))


def detect(gray):
    mask = ridge_mask(gray)
    drifts = list(range(-MAX_DRIFT_PX, MAX_DRIFT_PX + 1, 2))
    scores = np.array([shear(mask, d).sum(1) for d in drifts])
    found = []
    while scores.max() > 1200:
        i, y = np.unravel_index(scores.argmax(), scores.shape)
        row = shear(mask, drifts[i])[y]
        scores[:, max(0, y - 30) : y + 30] = 0
        xs = np.where(cv2.blur(row[None], (61, 1))[0] > 0.5)[0]
        if not len(xs):
            continue
        x0, x1 = int(xs[0]), int(xs[-1])
        length_mm = (x1 - x0) / DPI * 25.4
        fill = float(row[x0:x1].mean())
        name = min(FORMATS_MM, key=lambda k: abs(FORMATS_MM[k][0] - length_mm))
        deviation = abs(length_mm - FORMATS_MM[name][0]) / FORMATS_MM[name][0]
        if deviation < WIDTH_TOLERANCE and fill > MIN_FILL:
            angle = float(np.degrees(np.arctan(drifts[i] / gray.shape[1])))
            found.append((int(y), x0, x1, name, round(length_mm, 1), round(angle, 2)))
    return sorted(found)


if __name__ == "__main__":
    total = 0
    for path in sys.argv[1:]:
        cards = detect(cv2.imread(path, cv2.IMREAD_GRAYSCALE))
        total += len(cards)
        print(path, *cards, sep="\n  ")
    print("cards found:", total)
