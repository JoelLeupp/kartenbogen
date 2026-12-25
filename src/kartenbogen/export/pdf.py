"""Print-ready PDF in exact size, and a plan with numbered cuts."""

import io
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from kartenbogen.core.models import SheetSettings
from kartenbogen.core.units import MM_PER_INCH, mm_to_pt, mm_to_px
from kartenbogen.imaging.load import to_srgb
from kartenbogen.layout.marks import cut_lines, mark_lines
from kartenbogen.layout.pack import Cut, SheetLayout

JPEG_QUALITY = 95
MARK_WIDTH_PT = 0.35
SCALE_BAR_MM = 100
_A4_MM = (210.0, 297.0)


@dataclass(frozen=True)
class CardImage:
    path: Path
    title: str
    size_mm: tuple[float, float]


@dataclass(frozen=True)
class CutPlanTexts:
    title: str
    page: Callable[[int, int], str]
    cut: Callable[[int, Cut], str]


def _canvas(stream: io.BytesIO, title: str) -> Canvas:
    canvas = Canvas(stream, pageCompression=1)
    canvas.setTitle(title)
    canvas.setCreator("kartenbogen")
    return canvas


def _with_bleed(path: Path, size_mm: tuple[float, float], bleed_mm: float) -> ImageReader:
    """Read a card. The bleed is the mirrored edge of the picture."""
    with Image.open(path) as image:
        pixels = np.asarray(to_srgb(image))
    if bleed_mm:
        height, width = pixels.shape[:2]
        across = round(mm_to_px(bleed_mm, width / size_mm[0] * MM_PER_INCH))
        down = round(mm_to_px(bleed_mm, height / size_mm[1] * MM_PER_INCH))
        pixels = cv2.copyMakeBorder(pixels, down, down, across, across, cv2.BORDER_REFLECT)
    stream = io.BytesIO()
    Image.fromarray(pixels).save(stream, "JPEG", quality=JPEG_QUALITY, subsampling=0)
    stream.seek(0)
    return ImageReader(stream)


def sheets_pdf(
    sheets: list[SheetLayout],
    cards: dict[str, CardImage],
    settings: SheetSettings,
    title: str = "Kartenbogen",
) -> bytes:
    stream = io.BytesIO()
    canvas = _canvas(stream, title)
    images: dict[str, ImageReader] = {}
    for sheet in sheets:
        width, height = mm_to_pt(sheet.paper_width), mm_to_pt(sheet.paper_height)
        canvas.setPageSize((width, height))
        bleed = mm_to_pt(sheet.bleed)
        for placement in sheet.placements:
            card = cards[placement.key]
            if placement.key not in images:
                images[placement.key] = _with_bleed(card.path, card.size_mm, sheet.bleed)
            rect = placement.rect
            card_w, card_h = (mm_to_pt(side) for side in card.size_mm)
            canvas.saveState()
            center_x = mm_to_pt(rect.x + rect.width / 2)
            canvas.translate(center_x, height - mm_to_pt(rect.y + rect.height / 2))
            if (rect.width > rect.height) != (card_w > card_h):
                canvas.rotate(90)
            canvas.drawImage(
                images[placement.key],
                -card_w / 2 - bleed,
                -card_h / 2 - bleed,
                card_w + 2 * bleed,
                card_h + 2 * bleed,
            )
            canvas.restoreState()
        canvas.setStrokeGray(0)
        canvas.setLineWidth(MARK_WIDTH_PT)
        if settings.marks.value == "dashed":
            canvas.setDash(4, 3)
        for x1, y1, x2, y2 in mark_lines(sheet, settings.marks):
            canvas.line(mm_to_pt(x1), height - mm_to_pt(y1), mm_to_pt(x2), height - mm_to_pt(y2))
        canvas.setDash()
        if settings.scale_bar:
            _draw_scale_bar(canvas, sheet)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def _draw_scale_bar(canvas: Canvas, sheet: SheetLayout) -> None:
    """A bar at the bottom edge to check that nothing was scaled while printing."""
    length = SCALE_BAR_MM if sheet.paper_width > SCALE_BAR_MM + 30 else 20
    x, y = mm_to_pt((sheet.paper_width - length) / 2), mm_to_pt(2.2)
    end = x + mm_to_pt(length)
    canvas.line(x, y, end, y)
    for at in (x, end):
        canvas.line(at, y - 2, at, y + 2)
    canvas.setFont("Helvetica", 5)
    canvas.drawString(end + 4, y - 1.8, f"{length} mm")


def cut_plan_pdf(
    sheets: list[SheetLayout], cards: dict[str, CardImage], texts: CutPlanTexts
) -> bytes:
    """One A4 page per sheet: outlines, numbered cuts and a list of positions."""
    stream = io.BytesIO()
    canvas = _canvas(stream, texts.title)
    page_w, page_h = (mm_to_pt(side) for side in _A4_MM)
    side, top = 50, page_h - 50
    for number, sheet in enumerate(sheets, 1):
        canvas.setPageSize((page_w, page_h))
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(side, top, texts.page(number, len(sheets)))

        rows = -(-len(sheet.cuts) // 3)
        row_height = min(13.0, 330 / max(rows, 1))
        list_height = rows * row_height
        room_w, room_h = page_w - 2 * side, top - 45 - list_height - 60
        scale = min(room_w / sheet.paper_width, room_h / sheet.paper_height)
        left = (page_w - sheet.paper_width * scale) / 2
        upper = top - 35
        _draw_outline(canvas, sheet, cards, left, upper, scale)

        canvas.setFillGray(0)
        size = min(8.5, row_height * 0.75)
        canvas.setFont("Helvetica", size)
        start = upper - sheet.paper_height * scale - 30
        for i, cut in enumerate(sheet.cuts):
            column, row = divmod(i, rows)
            x = side + column * (page_w - 2 * side) / 3
            canvas.drawString(x, start - row * row_height, texts.cut(i + 1, cut))
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def _draw_outline(
    canvas: Canvas,
    sheet: SheetLayout,
    cards: dict[str, CardImage],
    left: float,
    upper: float,
    scale: float,
) -> None:
    def at(x: float, y: float) -> tuple[float, float]:
        return left + x * scale, upper - y * scale

    canvas.setLineWidth(0.6)
    canvas.setStrokeGray(0.6)
    x, y = at(0, sheet.paper_height)
    canvas.rect(x, y, sheet.paper_width * scale, sheet.paper_height * scale)
    canvas.setStrokeGray(0.75)
    for x1, y1, x2, y2 in cut_lines(sheet):
        canvas.line(*at(x1, y1), *at(x2, y2))
    canvas.setFillGray(0.4)
    canvas.setFont("Helvetica", 6)
    for placement in sheet.placements:
        r = placement.rect
        x, y = at(r.x + r.width / 2, r.y + r.height / 2)
        title = cards[placement.key].title
        while title and canvas.stringWidth(title, "Helvetica", 6) > r.width * scale - 6:
            title = title[:-1]
        canvas.drawCentredString(x, y - 2, title)

    canvas.setStrokeColorRGB(0.78, 0.37, 0.07)
    canvas.setLineWidth(0.5)
    for i, cut in enumerate(sheet.cuts, 1):
        # Neighbouring cuts lie close together: put their numbers at opposite ends.
        end = cut.start if i % 2 else cut.end
        shift = (-6 if i % 2 else 6) if end in (0, sheet.paper_width, sheet.paper_height) else 0
        inward = 0 if shift else (7 if i % 2 else -7)
        if cut.vertical:
            canvas.line(*at(cut.position, cut.start), *at(cut.position, cut.end))
            x, y = at(cut.position, end)
            y -= shift + inward
        else:
            canvas.line(*at(cut.start, cut.position), *at(cut.end, cut.position))
            x, y = at(end, cut.position)
            x += shift + inward
        canvas.setFillGray(1)
        canvas.circle(x, y, 5, stroke=1, fill=1)
        canvas.setFillGray(0)
        canvas.setFont("Helvetica-Bold", 5.5)
        canvas.drawCentredString(x, y - 2, str(i))
