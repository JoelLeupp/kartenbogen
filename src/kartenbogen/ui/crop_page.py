"""Screen 2: check the suggested frames, correct them and save the cards."""

from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QFrame, QSpinBox, QWidget

from kartenbogen import service
from kartenbogen.core.geometry import change_format, contains, make_frame
from kartenbogen.core.models import CardFormat, Frame, PageStatus, Scan, ScanPage
from kartenbogen.imaging.load import PageImage, load_page
from kartenbogen.storage.library import Library
from kartenbogen.ui import texts
from kartenbogen.ui.crop_canvas import CropCanvas
from kartenbogen.ui.crop_panel import CropPanel
from kartenbogen.ui.pictures import to_qimage
from kartenbogen.ui.widgets import button, column, label, row, show_error
from kartenbogen.ui.workers import Tasks


@dataclass(frozen=True)
class PageKey:
    scan_id: str
    index: int


class CropPage(QWidget):
    pages_changed = Signal()
    cards_saved = Signal(list)
    formats_changed = Signal()
    message = Signal(str)

    def __init__(self, tasks: Tasks) -> None:
        super().__init__()
        self._tasks = tasks
        self._library: Library | None = None
        self.key: PageKey | None = None
        self._scan: Scan | None = None
        self._page: ScanPage | None = None
        self._pixels: np.ndarray | None = None
        self._selected: str | None = None
        self._busy = False
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(1000)
        self._save_timer.timeout.connect(self._store)
        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(30)
        self._preview_timer.timeout.connect(self._show_preview)

        self.canvas = CropCanvas()
        self.canvas.selected.connect(self.select)
        self.canvas.edited.connect(self._frame_edited)
        self.canvas.remove_requested.connect(self.remove_frame)
        self.canvas.add_requested.connect(self.add_frame)
        self.panel = CropPanel()
        self.panel.format_chosen.connect(self.choose_format)
        self.panel.size_entered.connect(self._custom_size)
        self.panel.angle_changed.connect(self._set_angle)
        self.panel.turn_requested.connect(self.turn)
        self.panel.save_requested.connect(self.save)

        self.add_button = button(texts.ADD_FRAME)
        self.add_button.clicked.connect(lambda: self.add_frame())
        self.remove_button = button(texts.REMOVE_FRAME)
        self.remove_button.clicked.connect(self.remove_frame)
        self.detect_button = button(texts.DETECT_AGAIN)
        self.detect_button.clicked.connect(self.detect)
        self.dpi = QSpinBox()
        self.dpi.setRange(50, 2400)
        self.dpi.setSuffix(texts.DPI)
        self.dpi.setKeyboardTracking(False)
        self.dpi.setFixedWidth(92)
        self.dpi.setAccessibleName(texts.RESOLUTION)
        self.dpi.valueChanged.connect(self._set_dpi)

        area = QFrame()
        area.setObjectName("cropArea")
        tools = row(self.add_button, self.remove_button, self.detect_button, spacing=8)
        tools.addStretch(1)
        tools.addWidget(label(texts.RESOLUTION))
        tools.addWidget(self.dpi)
        middle = column(0, (24, 0, 24, 18))
        middle.addWidget(self.canvas, 1)
        middle.addLayout(tools)
        area.setLayout(middle)
        layout = row(area, self.panel, spacing=0)
        self.setLayout(layout)
        self._show()

    # Pages --------------------------------------------------------------

    def set_library(self, library: Library) -> None:
        self._library = library
        self.key = self._scan = self._page = self._pixels = None
        self._selected = None
        self._busy = False
        self.panel.set_formats(library.data.card_formats)
        self._show(texts.NO_SCANS)

    def set_formats(self) -> None:
        self.panel.set_formats(self._library.data.card_formats)
        self._show_panel()

    def pages(self, status: PageStatus) -> list[tuple[Scan, ScanPage]]:
        scans = sorted(self._library.scans.values(), key=lambda s: (s.added, s.name))
        return [(s, p) for s in scans for p in s.pages if p.status is status]

    def open_next(self) -> bool:
        """Open the first page that is still new. Returns False if there is none."""
        waiting = self.pages(PageStatus.NEW)
        if waiting:
            scan, page = waiting[0]
            self.open_page(PageKey(scan.id, page.index))
        else:
            self.close_page()
        return bool(waiting)

    def close_page(self) -> None:
        self._store_if_waiting()
        self.key = self._scan = self._page = self._pixels = None
        self._selected = None
        self._show(texts.NO_SCANS)
        self.pages_changed.emit()

    def open_page(self, key: PageKey, frame_id: str | None = None) -> None:
        self._store_if_waiting()
        scan = self._library.scans[key.scan_id]
        page = next(p for p in scan.pages if p.index == key.index)
        if key == self.key and self._pixels is not None:
            if frame_id:
                self.select(frame_id)
            return
        self.key, self._scan, self._page, self._pixels = key, scan, page, None
        self._selected = frame_id or (page.frames[0].id if page.frames else None)
        self._show(texts.LOADING)
        path = self._library.scan_path(scan)
        self._tasks.run(
            lambda: load_page(path, key.index).pixels,
            lambda pixels: self._loaded(key, pixels),
            lambda error: self._load_failed(key, error),
        )
        self.pages_changed.emit()

    def _loaded(self, key: PageKey, pixels: np.ndarray) -> None:
        if key == self.key:
            self._pixels = pixels
            self._show()

    def _load_failed(self, key: PageKey, error: Exception) -> None:
        if key == self.key:
            self._show(texts.SCAN_OPEN_ERROR.format(error=error))

    def open_card(self, card_id: str) -> bool:
        """Open the page a card came from."""
        card = self._library.cards[card_id]
        scan = self._library.scans.get(card.source.scan_id) if card.source else None
        for page in scan.pages if scan else []:
            for frame in page.frames:
                if frame.card_id == card_id:
                    self.open_page(PageKey(scan.id, page.index), frame.id)
                    return True
        return False

    def _show(self, text: str = "") -> None:
        ready = self._pixels is not None
        image = to_qimage(self._pixels) if ready else None
        self.canvas.show_page(image, self._page.frames if ready else [], text or texts.NO_SCANS)
        self.canvas.select(self._selected)
        for item in (self.add_button, self.detect_button, self.dpi):
            item.setEnabled(ready)
        if self._page:
            self.dpi.blockSignals(True)
            self.dpi.setValue(round(self._page.dpi))
            self.dpi.blockSignals(False)
        self._show_panel()

    def _show_panel(self) -> None:
        frame = self._frame()
        count = len(self._page.frames) if self._page and self._pixels is not None else 0
        self.panel.show_frame(frame, 0 if self._busy else count)
        self.remove_button.setEnabled(frame is not None)
        self._preview_timer.start()

    def _show_preview(self) -> None:
        inset = self._library.data.crop_inset_mm if self._library else 0
        self.panel.show_preview(self._pixels, self._frame(), inset)

    # Frames -------------------------------------------------------------

    def _frame(self) -> Frame | None:
        if not self._page or self._pixels is None:
            return None
        return next((f for f in self._page.frames if f.id == self._selected), None)

    def select(self, frame_id: str | None) -> None:
        self._selected = frame_id
        self.canvas.select(frame_id)
        self._show_panel()

    def _frame_edited(self) -> None:
        frame = self._frame()
        if frame:
            frame.certain = True  # checked by hand
        self._save_timer.start()
        self.canvas.update()
        self._show_panel()

    def add_frame(self, x: float | None = None, y: float | None = None) -> None:
        if self._pixels is None:
            return
        frame = self._frame()
        format_id = frame.format_id if frame else ""
        formats = self._library.data.card_formats
        chosen = self._library.format_by_id(format_id) or formats[0]
        landscape = frame.size_mm[0] >= frame.size_mm[1] if frame else True
        self._add(chosen, landscape, x, y)

    def _add(self, card_format: CardFormat, landscape: bool, x=None, y=None) -> None:
        page = self._page
        if x is None or y is None:
            x, y = self._free_place(card_format, landscape)
        frame = make_frame(card_format, (x, y), page.dpi, landscape)
        page.frames.append(frame)
        self._selected = frame.id
        self.canvas.select(frame.id)
        self._frame_edited()
        self.pages_changed.emit()

    def _free_place(self, card_format: CardFormat, landscape: bool) -> tuple[float, float]:
        """A place where the new frame does not hide another one, or the middle."""
        page = self._page
        middle = (page.width_px / 2, page.height_px / 2)
        height = make_frame(card_format, middle, page.dpi, landscape).size_px[1]
        steps = int(page.height_px / height * 4)
        for i in range(steps):
            y = height / 2 + i * height / 4
            if y + height / 2 > page.height_px:
                break
            probes = [(middle[0], y + part * height) for part in (-0.45, 0, 0.45)]
            if not any(contains(f, point) for f in page.frames for point in probes):
                return middle[0], y
        return middle

    def remove_frame(self) -> None:
        frame = self._frame()
        if not frame:
            return
        self._page.frames.remove(frame)
        self._selected = self._page.frames[0].id if self._page.frames else None
        self.canvas.select(self._selected)
        self._frame_changed_list()

    def _frame_changed_list(self) -> None:
        self._save_timer.start()
        self.canvas.update()
        self._show_panel()
        self.pages_changed.emit()

    def choose_format(self, card_format: CardFormat, landscape: bool) -> None:
        if self._pixels is None:
            return
        frame = self._frame()
        if not frame:
            self._add(card_format, landscape)
            return
        index = self._page.frames.index(frame)
        changed = change_format(frame, card_format, self._page.dpi, landscape)
        self._page.frames[index] = changed
        self._frame_edited()

    def _custom_size(self, width: float, height: float) -> None:
        if not self._library:
            return
        try:
            card_format = self._library.ensure_format(width, height)
        except OSError as error:
            show_error(self, texts.SAVE_ERROR.format(error=error))
            return
        self.panel.set_formats(self._library.data.card_formats)
        self.panel.custom.setChecked(False)
        self.choose_format(card_format, width >= height)
        self.formats_changed.emit()

    def _set_angle(self, angle: float) -> None:
        frame = self._frame()
        if frame:
            frame.angle_deg = angle
            self._frame_edited()

    def turn(self) -> None:
        frame = self._frame()
        if frame:
            frame.quarter_turns = (frame.quarter_turns + 1) % 4
            self._save_timer.start()
            self._show_panel()

    def _set_dpi(self, dpi: int) -> None:
        """Another resolution changes the size of all frames in pixels."""
        page = self._page
        if not page or self._pixels is None:
            return
        factor = dpi / page.dpi
        page.dpi = float(dpi)
        for frame in page.frames:
            frame.size_px = (frame.size_px[0] * factor, frame.size_px[1] * factor)
        self._frame_changed_list()

    def detect(self) -> None:
        """Replace the frames of this page by new suggestions."""
        if self._pixels is None:
            return
        key, library = self.key, self._library
        image = PageImage(self._pixels, self._page.dpi)
        self.detect_button.setEnabled(False)

        def done(found: ScanPage) -> None:
            if key != self.key:
                return
            # Cards that were saved before keep their link where the place matches.
            for frame in found.frames:
                for old in self._page.frames:
                    if old.card_id and contains(frame, old.center_px):
                        frame.card_id = old.card_id
                        frame.quarter_turns = old.quarter_turns
            self._page.frames = found.frames
            self._page.dpi = found.dpi
            self._selected = found.frames[0].id if found.frames else None
            self._show()
            self._frame_changed_list()

        self._tasks.run(lambda: service.analyse_page(library, image, key.index), done)

    # Saving -------------------------------------------------------------

    def _store(self) -> None:
        self._save_timer.stop()
        if self._scan and self._library:
            try:
                self._library.save_scan(self._scan)
            except OSError as error:
                self.message.emit(texts.SAVE_ERROR.format(error=error))

    def _store_if_waiting(self) -> None:
        if self._save_timer.isActive():
            self._store()

    def save(self) -> None:
        if self._pixels is None or not self._page.frames or self._busy:
            return
        library, scan, page, pixels = self._library, self._scan, self._page, self._pixels
        self._save_timer.stop()
        self._set_busy(True)
        self.message.emit(texts.SAVING)
        self._tasks.run(
            lambda: service.save_page(library, scan, page, pixels),
            lambda cards: self._saved(library, cards),
            self._save_failed,
        )

    def certain_pages(self) -> list[tuple[Scan, ScanPage]]:
        return [(s, p) for s, p in self.pages(PageStatus.NEW) if not p.needs_review]

    def save_certain(self) -> None:
        """Save all new pages without open questions in one step."""
        if self._busy:
            return
        self._store_if_waiting()
        library, tasks, waiting = self._library, self._tasks, self.certain_pages()

        def work() -> list:
            cards = []
            for scan, page in waiting:
                if tasks.closed:
                    break
                pixels = load_page(library.scan_path(scan), page.index).pixels
                cards += service.save_page(library, scan, page, pixels)
            return cards

        self._set_busy(True)
        self.message.emit(texts.SAVING)
        self._tasks.run(work, lambda cards: self._saved(library, cards), self._save_failed)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.canvas.setEnabled(not busy)
        self.panel.setEnabled(not busy)
        for item in (self.add_button, self.remove_button, self.detect_button, self.dpi):
            item.setEnabled(not busy and self._pixels is not None)
        self._show_panel()

    def _saved(self, library: Library, cards: list) -> None:
        if library is not self._library:
            return
        self._set_busy(False)
        self.cards_saved.emit(cards)

    def _save_failed(self, error: Exception) -> None:
        self._set_busy(False)
        self.pages_changed.emit()
        show_error(self, texts.SAVE_ERROR.format(error=error))

    def finish(self) -> None:
        self._store_if_waiting()
