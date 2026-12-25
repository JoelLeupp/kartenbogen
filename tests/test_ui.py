import shutil

import numpy as np
import pikepdf
import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QFontDatabase, QMouseEvent
from PySide6.QtPrintSupport import QPrinter
from synthetic import add_white_card, white_page

from kartenbogen import selftest, service
from kartenbogen.core.formats import default_card_formats
from kartenbogen.core.geometry import corners
from kartenbogen.core.models import MarkStyle, PageStatus, SheetSettings
from kartenbogen.export.pdf import sheets_pdf
from kartenbogen.imaging.crop import encode_png
from kartenbogen.storage.app_config import AppConfig, load_config, save_config
from kartenbogen.storage.library import Library
from kartenbogen.ui.dialogs import SettingsDialog
from kartenbogen.ui.main_window import MainWindow
from kartenbogen.ui.printing import print_pdf, set_paper
from kartenbogen.ui.sidebar import CROP, SHEET

POSTCARD, A6, BOOKMARK = default_card_formats()


@pytest.fixture
def library(tmp_path):
    return Library.open(tmp_path / "library")


@pytest.fixture
def window(qtbot, library):
    result = MainWindow(library, AppConfig())
    qtbot.addWidget(result)
    result.show()
    yield result
    result.close()


@pytest.fixture(scope="module")
def scan_file(tmp_path_factory):
    page = white_page(height=2700)
    add_white_card(page, POSTCARD, (1100, 700), angle=0.4)
    add_white_card(page, POSTCARD, (1150, 2000), seed=4)
    path = tmp_path_factory.mktemp("scan") / "Blumen.png"
    Image.fromarray(page).save(path, dpi=(300, 300), compress_level=1)
    return path


def fill(library, postcards=4, bookmarks=2):
    cards = []
    for card_format, count in ((POSTCARD, postcards), (BOOKMARK, bookmarks)):
        size = (card_format.width_mm, card_format.height_mm)
        for i in range(count):
            pixels = np.full((round(size[1] * 4), round(size[0] * 4), 3), 40 * i, np.uint8)
            cards.append(library.add_card(encode_png(pixels, 101.6), card_format, size, 101.6))
    return cards


def show_cards(window):
    window.sheet_page.refresh()
    window._show_labels()


def choose(window, cards):
    for card in cards:
        window.sheet_page.grid.toggle(card.id)


def import_and_open(qtbot, window, path):
    window.import_files([path])
    qtbot.waitUntil(lambda: window.crop_page._pixels is not None, timeout=20000)


def test_font_is_part_of_the_app(qapp):
    assert "Figtree" in QFontDatabase.families()


def test_import_crop_and_save(qtbot, window, library, scan_file):
    import_and_open(qtbot, window, scan_file)
    assert window.stack.currentIndex() == CROP
    page = window.crop_page
    assert len(page._page.frames) == 2
    page.turn()
    page.save()
    qtbot.waitUntil(lambda: window.stack.currentIndex() == SHEET, timeout=20000)
    assert [card.size_mm for card in library.cards_sorted()] == [(100, 150), (150, 100)]
    assert len(window.sheet_page.grid.cards()) == 2
    assert not page.pages(PageStatus.NEW)


def test_save_all_certain_pages(qtbot, window, library, scan_file):
    import_and_open(qtbot, window, scan_file)
    window.crop_page.save_certain()
    qtbot.waitUntil(lambda: len(library.cards) == 2, timeout=20000)
    qtbot.waitUntil(lambda: window.stack.currentIndex() == SHEET, timeout=5000)


def test_file_in_the_inbox_appears_without_a_click(qtbot, window, library, scan_file):
    window._inbox_timer.setInterval(50)
    shutil.copy(scan_file, library.inbox / "neu.png")
    qtbot.waitUntil(lambda: len(library.scans) == 1, timeout=20000)
    qtbot.waitUntil(lambda: window.sidebar._scans.count() == 2, timeout=5000)
    assert (library.inbox / "neu.png").exists()


def mouse(widget, kind, point):
    button = Qt.MouseButton.LeftButton
    event = QMouseEvent(
        kind, point, widget.mapToGlobal(point), button, button, Qt.KeyboardModifier.NoModifier
    )
    {
        QEvent.Type.MouseButtonPress: widget.mousePressEvent,
        QEvent.Type.MouseMove: widget.mouseMoveEvent,
        QEvent.Type.MouseButtonRelease: widget.mouseReleaseEvent,
    }[kind](event)


def drag(widget, start, end):
    mouse(widget, QEvent.Type.MouseButtonPress, start)
    mouse(widget, QEvent.Type.MouseMove, end)
    widget.grab()  # paints the magnifier
    mouse(widget, QEvent.Type.MouseButtonRelease, end)


def test_frames_by_hand(qtbot, window, library, scan_file):
    import_and_open(qtbot, window, scan_file)
    page, canvas = window.crop_page, window.crop_page.canvas
    first = page._page.frames[0]
    before = first.center_px
    middle = canvas._to_screen(before)
    drag(canvas, middle, middle + QPointF(20, 10))
    scale = canvas._scale()
    assert first.center_px == pytest.approx((before[0] + 20 / scale, before[1] + 10 / scale))

    size = first.size_px
    corner = canvas._to_screen(corners(first)[2])
    drag(canvas, corner, corner + QPointF(-30, -20))
    assert first.size_px[0] < size[0]
    assert first.size_px[0] / first.size_px[1] == pytest.approx(1.5)

    qtbot.keyClick(canvas, Qt.Key.Key_Delete)
    assert len(page._page.frames) == 1
    page.add_frame()
    page.choose_format(BOOKMARK, False)
    added = page._page.frames[-1]
    assert added.size_mm == (55, 200)
    page.panel.size_fields.set_texts("12,5", "8")
    page.panel.size_fields.submit()
    changed = page._page.frames[-1]
    assert changed.size_mm == (125, 80)
    assert library.format_by_id(changed.format_id)
    page.panel.angle.slider.setValue(15)
    assert changed.angle_deg == pytest.approx(1.5)

    page.dpi.setValue(600)
    assert changed.size_px[0] == pytest.approx(125 / 25.4 * 600)
    page.finish()
    stored = Library.open(library.root).scans[page._scan.id].pages[0]
    assert stored.frames == page._page.frames


def test_invalid_size_is_marked_and_ignored(window):
    fields = window.sheet_page.panel.size_fields
    fields.set_texts("abc", "42")
    fields.submit()
    assert fields.width_field.property("invalid")
    assert window.library.data.sheet.paper_width_mm == 297


def test_sheet_follows_selection_and_settings(qtbot, window, library):
    cards = fill(library)
    show_cards(window)
    page = window.sheet_page
    assert not page.panel.save_button.isEnabled()
    choose(window, [cards[0], cards[1], cards[4], cards[5]])
    qtbot.waitUntil(lambda: len(page._result.sheets) == 1, timeout=5000)
    assert page._info.text() == "8 Karten auf A3, 83 % belegt"
    page.panel.papers.buttons_by_value["a4"].click()
    qtbot.waitUntil(lambda: "A4" in page._info.text(), timeout=5000)
    page.panel.papers.buttons_by_value["a3"].click()
    qtbot.waitUntil(lambda: "A3" in page._info.text(), timeout=5000)

    page.panel._step(cards[0].id, 1)
    assert not library.data.sheet.fill
    qtbot.waitUntil(lambda: page._result.counts[cards[0].id] == 3, timeout=5000)
    page.panel.marks.buttons_by_value[MarkStyle.DASHED].click()
    page.finish()
    assert Library.open(library.root).data.sheet.marks is MarkStyle.DASHED


def test_label_for_the_selection(qtbot, window, library):
    cards = fill(library)
    library.add_label("floral")
    show_cards(window)
    choose(window, cards[:3])
    window.sheet_page._set_label("floral", True)
    assert [("floral" in card.labels) for card in cards] == [True] * 3 + [False] * 3
    window._choose_label("floral")
    assert {card.id for card in window.sheet_page.grid.cards()} == {c.id for c in cards[:3]}
    window._change_labels(lambda: library.delete_label("floral"))
    assert len(window.sheet_page.grid.cards()) == 6


def test_turn_cards(qtbot, window, library):
    cards = fill(library, 1, 0)
    show_cards(window)
    window.sheet_page._turn(cards, 1)
    qtbot.waitUntil(lambda: cards[0].size_mm == (100, 150), timeout=5000)
    qtbot.waitUntil(lambda: library.thumbnail_path(cards[0]).exists(), timeout=5000)
    with Image.open(library.image_path(cards[0])) as image:
        assert image.size == (400, 600)


def test_pdf_and_cut_plan_are_written(qtbot, window, library, tmp_path):
    cards = fill(library)
    show_cards(window)
    window.sheet_page.panel.settings.cut_plan = True
    choose(window, cards)
    qtbot.waitUntil(lambda: bool(window.sheet_page._result.sheets), timeout=5000)
    window.sheet_page.write_pdf(tmp_path / "Bogen.pdf")
    qtbot.waitUntil((tmp_path / "Bogen Schnittplan.pdf").exists, timeout=10000)
    assert (tmp_path / "Bogen.pdf").read_bytes().startswith(b"%PDF")


def test_print_keeps_the_exact_size(qtbot, window, library, tmp_path):
    cards = fill(library, 1, 0)
    show_cards(window)
    choose(window, cards)
    page = window.sheet_page
    qtbot.waitUntil(lambda: bool(page._result.sheets), timeout=5000)
    settings = SheetSettings(paper_width_mm=420, paper_height_mm=297)
    printer = QPrinter()
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(tmp_path / "print.pdf"))
    set_paper(printer, settings)
    page.panel._set_paper(420, 297)
    qtbot.waitUntil(lambda: page._result.sheets[0].paper_width == 420, timeout=5000)
    result, images, _ = page._output()
    print_pdf(sheets_pdf(result.sheets, images, settings), printer)
    with pikepdf.open(tmp_path / "print.pdf") as pdf:
        box = [float(v) for v in pdf.pages[0].MediaBox]
    assert box[2:] == pytest.approx([420 / 25.4 * 72, 297 / 25.4 * 72], abs=1)


def test_settings_dialog(window, library):
    dialog = SettingsDialog(window, library, library.inbox)
    dialog.table.item(0, 1).setText("14,9")
    dialog._add_row("", "Mini", 80, 50)
    dialog._accept()
    assert [f.name for f in dialog.formats] == ["Postkarte", "Postkarte A6", "Lesezeichen", "Mini"]
    assert dialog.formats[0].width_mm == 149
    assert dialog.formats[0].id == POSTCARD.id
    assert dialog.chosen_inbox() is None


def test_many_cards_are_painted_quickly(qtbot, window, library):
    base = fill(library, 1, 0)[0]
    cards = [base.model_copy(update={"id": str(i)}) for i in range(500)]
    grid = window.sheet_page.grid
    grid.set_groups([("Alle", cards)], "")
    assert grid.height() > 5000
    grid.toggle("499")
    assert grid.selected == ["499"]


def test_config_round_trip():
    save_config(AppConfig(library_folder="/x"))
    assert load_config().library_folder == "/x"


def test_page_picture_exists_after_import(library, scan_file):
    scan, _ = service.import_scan(library, scan_file)
    assert service.page_picture(library, scan, scan.pages[0]).exists()


def test_self_test_of_the_packages(qapp):
    selftest.run()
