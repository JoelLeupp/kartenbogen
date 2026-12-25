"""Print the finished PDF in its exact size."""

import pypdfium2
from PySide6.QtCore import QMarginsF, QRectF, QSizeF
from PySide6.QtGui import QImage, QPageLayout, QPageSize, QPainter
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QWidget

from kartenbogen.core.models import SheetSettings
from kartenbogen.core.units import PT_PER_INCH
from kartenbogen.imaging.load import PDFIUM_LOCK

MAX_DPI = 400


def choose_printer(parent: QWidget, settings: SheetSettings, pages: int) -> QPrinter | None:
    """Show the print dialog of the system with the paper already set."""
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    set_paper(printer, settings)
    dialog = QPrintDialog(printer, parent)
    dialog.setMinMax(1, pages)
    if dialog.exec() != QPrintDialog.DialogCode.Accepted:
        return None
    return printer


def set_paper(printer: QPrinter, settings: SheetSettings) -> None:
    width, height = settings.paper_width_mm, settings.paper_height_mm
    portrait = QSizeF(min(width, height), max(width, height))
    size = QPageSize(portrait, QPageSize.Unit.Millimeter)
    orientation = (
        QPageLayout.Orientation.Landscape if width > height else QPageLayout.Orientation.Portrait
    )
    printer.setFullPage(True)
    printer.setPageLayout(QPageLayout(size, orientation, QMarginsF(0, 0, 0, 0)))


def print_pdf(pdf: bytes, printer: QPrinter) -> None:
    """Paint every page 1:1 on the paper, without fitting it to the printable area."""
    with PDFIUM_LOCK:
        _print_pdf(pdf, printer)


def _print_pdf(pdf: bytes, printer: QPrinter) -> None:
    printer.setFullPage(True)
    dpi = min(printer.resolution(), MAX_DPI)
    document = pypdfium2.PdfDocument(pdf)
    try:
        first = printer.fromPage() or 1
        last = min(printer.toPage() or len(document), len(document))
        painter = QPainter()
        if not painter.begin(printer):
            raise OSError("the printer does not accept the job")
        try:
            for index in range(first - 1, last):
                if index > first - 1:
                    printer.newPage()
                page = document[index]
                pixels = page.render(scale=dpi / PT_PER_INCH, rev_byteorder=True).to_numpy()
                height, width = pixels.shape[:2]
                line = pixels.strides[0]
                image = QImage(pixels.data, width, height, line, QImage.Format.Format_RGB888)
                factor = printer.resolution() / PT_PER_INCH
                size = page.get_size()
                painter.drawImage(QRectF(0, 0, size[0] * factor, size[1] * factor), image)
        finally:
            painter.end()
    finally:
        document.close()
