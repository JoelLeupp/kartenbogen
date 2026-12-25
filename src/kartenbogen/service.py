"""Steps that connect storage and image processing. Safe to run in a worker thread."""

import io
import logging
from pathlib import Path

import numpy as np
from PIL import Image

from kartenbogen.core.geometry import effective_dpi
from kartenbogen.core.models import Card, CardSource, PageStatus, Scan, ScanPage
from kartenbogen.imaging.crop import card_size_mm, crop_card, encode_png, make_thumbnail
from kartenbogen.imaging.detect import detect_cards
from kartenbogen.imaging.load import PageImage, load_page, page_count
from kartenbogen.storage.files import write_bytes_atomic
from kartenbogen.storage.library import THUMBNAILS, Library

log = logging.getLogger(__name__)

_OTHER_DPI = (300.0, 600.0, 400.0, 200.0, 150.0)


def analyse_page(library: Library, page: PageImage, index: int) -> ScanPage:
    """Suggest frames for one page. Tries other resolutions if nothing fits."""
    height, width = page.pixels.shape[:2]
    formats = library.data.card_formats
    frames = detect_cards(page, formats)
    dpi = page.dpi
    if not frames:
        for other in _OTHER_DPI:
            if abs(other - page.dpi) < 1:
                continue
            found = detect_cards(PageImage(page.pixels, other), formats)
            if any(frame.certain for frame in found):
                frames, dpi = found, other
                for frame in frames:
                    frame.certain = False
                break
    return ScanPage(index=index, width_px=width, height_px=height, dpi=dpi, frames=frames)


def import_scan(library: Library, path: Path) -> tuple[Scan, bool]:
    """Copy a scan into the library and suggest frames on every page.

    Returns the scan and False if it was already there.
    """
    scan, is_new = library.add_original(path)
    if not is_new:
        return scan, False
    try:
        stored = library.scan_path(scan)
        for index in range(page_count(stored)):
            image = load_page(stored, index)
            page = analyse_page(library, image, index)
            scan.pages.append(page)
            _save_page_picture(page_picture(library, scan, page), image.pixels)
    except Exception:
        library.discard_original(scan)
        raise
    library.save_scan(scan)
    return scan, True


def save_page(library: Library, scan: Scan, page: ScanPage, pixels: np.ndarray) -> list[Card]:
    """Cut out all frames of a page. Cards that were saved before are replaced."""
    cards = []
    for frame in page.frames:
        image = crop_card(pixels, frame, library.data.crop_inset_mm)
        size = card_size_mm(frame)
        card_format = library.format_by_id(frame.format_id) or library.ensure_format(*size)
        dpi = effective_dpi(frame)
        png = encode_png(image, dpi)
        card = library.cards.get(frame.card_id or "")
        if card:
            library.replace_image(card, png, card_format, size, dpi)
        else:
            source = CardSource(
                scan_id=scan.id, file=scan.file, page=page.index + 1, frame_id=frame.id
            )
            card = library.add_card(png, card_format, size, dpi, source)
            frame.card_id = card.id
        frame.certain = True
        thumbnail(library, card)
        cards.append(card)
    page.status = PageStatus.DONE
    library.save_scan(scan)
    return cards


def turn_card(library: Library, card: Card, quarter_turns: int) -> None:
    """Turn a saved card clockwise by quarter turns, without loss."""
    with Image.open(library.image_path(card)) as image:
        pixels = np.asarray(image.convert("RGB"))
    turned = np.ascontiguousarray(np.rot90(pixels, -quarter_turns % 4))
    size = card.size_mm[::-1] if quarter_turns % 2 else card.size_mm
    card_format = library.format_by_id(card.format_id) or library.ensure_format(*size)
    library.replace_image(card, encode_png(turned, card.dpi), card_format, size, card.dpi)
    thumbnail(library, card)
    scan = library.scans.get(card.source.scan_id) if card.source else None
    for page in scan.pages if scan else []:
        for frame in page.frames:
            if frame.card_id == card.id:
                frame.quarter_turns = (frame.quarter_turns + quarter_turns) % 4
                library.save_scan(scan)


def page_picture(library: Library, scan: Scan, page: ScanPage) -> Path:
    """Path of the small picture of a scanned page."""
    return library.root / THUMBNAILS / f"scan-{scan.id}-{page.index}.jpg"


def _save_page_picture(path: Path, pixels: np.ndarray) -> None:
    small = Image.fromarray(pixels)
    small.thumbnail((200, 200))
    stream = io.BytesIO()
    small.save(stream, "JPEG", quality=85)
    write_bytes_atomic(path, stream.getvalue())


def thumbnail(library: Library, card: Card) -> Path:
    """Return the path of the small preview image and create it if needed."""
    path = library.thumbnail_path(card)
    if not path.exists():
        write_bytes_atomic(path, make_thumbnail(library.image_path(card)))
    return path
