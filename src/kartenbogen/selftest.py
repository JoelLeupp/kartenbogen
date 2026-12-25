"""Check that a finished package contains everything it needs.

Started with `--self-test`: imports a drawn scan, saves its card and writes a
PDF in a temporary folder, without showing a window.
"""

import tempfile
from pathlib import Path

import numpy as np
from PIL import Image
from PySide6.QtGui import QFontDatabase

from kartenbogen import service
from kartenbogen.core.models import SheetSettings
from kartenbogen.export.pdf import CardImage, sheets_pdf
from kartenbogen.imaging.load import load_page
from kartenbogen.layout.pack import SheetItem, arrange
from kartenbogen.storage.app_config import AppConfig
from kartenbogen.storage.library import Library
from kartenbogen.ui import theme
from kartenbogen.ui.main_window import MainWindow


def run() -> None:
    if theme.FAMILY not in QFontDatabase.families():
        raise RuntimeError("the font is missing")
    if theme.icon("check").pixmap(16, 16).isNull():
        raise RuntimeError("icons cannot be shown")
    with tempfile.TemporaryDirectory() as folder:
        library = Library.open(Path(folder) / "library")
        page = np.full((2600, 2480, 3), 45, np.uint8)
        page[600:1781, 300:2072] = 250
        source = Path(folder) / "scan.png"
        Image.fromarray(page).save(source, dpi=(300, 300))
        scan, _ = service.import_scan(library, source)
        pixels = load_page(library.scan_path(scan)).pixels
        cards = service.save_page(library, scan, scan.pages[0], pixels)
        if len(cards) != 1:
            raise RuntimeError(f"{len(cards)} cards found instead of 1")
        card, settings = cards[0], SheetSettings()
        sheets = arrange([SheetItem(card.id, *card.size_mm)], settings).sheets
        images = {card.id: CardImage(library.image_path(card), card.title, card.size_mm)}
        pdf = Path(folder) / "sheet.pdf"
        pdf.write_bytes(sheets_pdf(sheets, images, settings))
        load_page(pdf)
        window = MainWindow(library, AppConfig())
        window.grab()
        window.close()
