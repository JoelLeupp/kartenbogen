"""Screen 1: cards by label, the print sheet and its settings."""

from collections import Counter
from datetime import date
from functools import partial
from pathlib import Path

from pypdfium2 import PdfiumError
from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QInputDialog,
    QMenu,
    QWidget,
)

from kartenbogen import service
from kartenbogen.core.models import Card, SheetSettings
from kartenbogen.export.pdf import CardImage, CutPlanTexts, cut_plan_pdf, sheets_pdf
from kartenbogen.layout.marks import marks_have_room
from kartenbogen.layout.pack import LayoutResult, SheetItem, arrange
from kartenbogen.storage.files import write_bytes_atomic
from kartenbogen.storage.library import Library
from kartenbogen.ui import texts, theme
from kartenbogen.ui.card_grid import CardGrid
from kartenbogen.ui.pictures import CardPictures
from kartenbogen.ui.printing import choose_printer, print_pdf
from kartenbogen.ui.sheet_panel import SheetPanel
from kartenbogen.ui.sheet_view import SheetView
from kartenbogen.ui.widgets import (
    FlowLayout,
    ask,
    button,
    clear_layout,
    column,
    label,
    row,
    scroll_area,
    show_error,
)
from kartenbogen.ui.workers import Tasks

WITHOUT_LABEL = ""


class SheetPage(QWidget):
    labels_changed = Signal()
    crop_requested = Signal(str)
    message = Signal(str)

    def __init__(self, tasks: Tasks) -> None:
        super().__init__()
        self._tasks = tasks
        self._layout_tasks = Tasks(self)
        self._library: Library | None = None
        self._filter: str | None = None  # None shows all labels
        self._counts: dict[str, int] = {}
        self._result = LayoutResult()
        self._index = 0
        self._version = 0
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._compute)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(800)
        self._save_timer.timeout.connect(self._save_settings)

        self.pictures = CardPictures(self)
        self.grid = CardGrid(self.pictures)
        self.grid.selection_changed.connect(self._selection_changed)
        self.grid.menu_requested.connect(self._show_menu)
        self.view = SheetView(self.pictures)
        self.panel = SheetPanel()
        self.panel.settings_changed.connect(self._settings_changed)
        self.panel.counts_changed.connect(self._counts_changed)
        self.panel.save_requested.connect(self.save_pdf)
        self.panel.print_requested.connect(self.print_sheets)

        layout = row(spacing=0)
        layout.addWidget(self._build_cards())
        layout.addWidget(self._build_sheet(), 1)
        layout.addWidget(self.panel)
        self.setLayout(layout)

        escape = QShortcut(QKeySequence("Escape"), self)
        escape.activated.connect(self.clear_selection)

    def _build_cards(self) -> QWidget:
        area = QFrame()
        area.setObjectName("cardArea")
        area.setFixedWidth(theme.CARDS_WIDTH)
        self.label_box = QFrame()
        self.label_box.setObjectName("labelBox")
        effect = QGraphicsDropShadowEffect(self.label_box)
        effect.setBlurRadius(14)
        effect.setOffset(0, 2)
        effect.setColor(theme.shadow(0.16))
        self.label_box.setGraphicsEffect(effect)
        self._label_title = label(name="section")
        self._chips = FlowLayout()
        chips = QWidget()
        chips.setLayout(self._chips)
        self._chip_area = scroll_area(chips)
        box = column(10, (16, 14, 16, 14))
        head = row(self._label_title)
        head.addStretch(1)
        for turns, icon, tip in (
            (-1, "turn-left", texts.TURN_LEFT),
            (1, "turn-right", texts.TURN_RIGHT),
        ):
            turn = button("", "step")
            turn.setIcon(theme.icon(icon))
            turn.setToolTip(tip)
            turn.setAccessibleName(tip)
            turn.clicked.connect(partial(self._turn_selected, turns))
            head.addWidget(turn)
        box.addLayout(head)
        box.addWidget(self._chip_area)
        self.label_box.setLayout(box)
        self.label_box.hide()

        layout = column()
        layout.addWidget(scroll_area(self.grid), 1)
        holder = column(0, (14, 6, 14, 14))
        holder.addWidget(self.label_box)
        layout.addLayout(holder)
        area.setLayout(layout)
        return area

    def _build_sheet(self) -> QWidget:
        area = QFrame()
        area.setObjectName("sheetArea")
        self._info = label(name="sheetInfo")
        self._warning = label(name="warning", wrap=True)
        self._warning.hide()
        self._previous, self._next = button("‹", "tight"), button("›", "tight")
        for item, by in ((self._previous, -1), (self._next, 1)):
            item.setFixedWidth(44)
            item.clicked.connect(partial(self._turn_page, by))
        self._previous.setAccessibleName("Vorheriger Bogen")
        self._next.setAccessibleName("Nächster Bogen")
        self._page_label = label(name="value")
        self._pager = QWidget()
        self._pager.setLayout(row(self._previous, self._page_label, self._next, spacing=12))
        self._pager.hide()

        layout = column(10, (16, 16, 16, 20))
        layout.addWidget(self.view, 1)
        for widget in (self._info, self._pager, self._warning):
            line = row()
            line.addStretch(1)
            line.addWidget(widget, 0 if widget is not self._warning else 20)
            line.addStretch(1)
            layout.addLayout(line)
        area.setLayout(layout)
        return area

    # Library and cards --------------------------------------------------

    def set_library(self, library: Library) -> None:
        self._library = library
        self._filter = None
        self._counts = {}
        self.pictures.set_library(library)
        self.grid.set_selected([])
        self.panel.load(library.data.sheet)
        self.refresh()

    def set_filter(self, name: str | None) -> None:
        self._filter = name
        self._show_cards()

    def refresh(self) -> None:
        """Show changes in the library."""
        if self._filter and self._filter not in self._library.data.labels:
            self._filter = None
        known = [i for i in self.grid.selected if i in self._library.cards]
        self.grid.set_selected(known)
        self._show_cards()
        self._selection_changed()

    def _show_cards(self) -> None:
        cards = self._library.cards_sorted()
        groups = []
        for name in self._library.data.labels:
            members = [card for card in cards if name in card.labels]
            if members and self._filter in (None, name):
                groups.append((name, members))
        without = [card for card in cards if not card.labels]
        if without and self._filter in (None, WITHOUT_LABEL):
            groups.append((texts.WITHOUT_LABEL, without))
        self.grid.set_groups(groups, texts.NO_CARDS_WITH_LABEL if cards else texts.NO_CARDS)

    def _selected_cards(self) -> list[Card]:
        cards = self._library.cards
        return [cards[i] for i in self.grid.selected if i in cards]

    def clear_selection(self) -> None:
        self.grid.set_selected([])
        self._selection_changed()

    def _selection_changed(self) -> None:
        for card_id in self.grid.selected:
            self._counts.setdefault(card_id, 1)
        self._counts = {i: n for i, n in self._counts.items() if i in self.grid.selected}
        self._show_label_box()
        self._timer.start()

    # Labels -------------------------------------------------------------

    def _show_label_box(self) -> None:
        cards = self._selected_cards()
        clear_layout(self._chips)
        self.label_box.setVisible(bool(cards))
        if not cards:
            return
        self._label_title.setText(texts.assign_label(len(cards)))
        for name in self._library.data.labels:
            chip = button(name, "chip", checkable=True)
            chip.setChecked(all(name in card.labels for card in cards))
            chip.clicked.connect(partial(self._set_label, name))
            self._chips.addWidget(chip)
        new = button(texts.NEW_LABEL, "chip")
        new.clicked.connect(self._new_label)
        self._chips.addWidget(new)
        height = self._chips.heightForWidth(theme.CARDS_WIDTH - 28 - 32 - 10)
        self._chip_area.setFixedHeight(min(height + 2, 150))

    def _set_label(self, name: str, present: bool) -> None:
        self._change(lambda: self._library.set_label(self._selected_cards(), name, present))

    def _new_label(self) -> None:
        name, accepted = QInputDialog.getText(self, texts.NEW_LABEL_TITLE, texts.NEW_LABEL_PROMPT)
        if accepted and name.strip():

            def create() -> None:
                self._library.set_label(self._selected_cards(), self._library.add_label(name), True)

            self._change(create)

    def _change(self, action) -> None:
        """Run a quick change of the library and show the result."""
        try:
            action()
        except OSError as error:
            show_error(self, texts.SAVE_ERROR.format(error=error))
        self.refresh()
        self.labels_changed.emit()

    # Menu of a card -----------------------------------------------------

    def _show_menu(self, card_id: str, point: QPoint) -> None:
        card = self._library.cards[card_id]
        several = self._selected_cards() if card_id in self.grid.selected else [card]
        menu = QMenu(self)
        menu.addAction(texts.RENAME, lambda: self._rename(card))
        menu.addAction(texts.TURN_RIGHT, lambda: self._turn(several, 1))
        menu.addAction(texts.TURN_LEFT, lambda: self._turn(several, -1))
        if card.source and card.source.scan_id in self._library.scans:
            menu.addAction(texts.CROP_AGAIN, lambda: self.crop_requested.emit(card_id))
        menu.addSeparator()
        if self.grid.selected:
            menu.addAction(texts.CLEAR_SELECTION, self.clear_selection)
        menu.addAction(texts.DELETE, lambda: self._delete(several))
        menu.exec(point)
        menu.deleteLater()

    def _rename(self, card: Card) -> None:
        name, accepted = QInputDialog.getText(
            self, texts.RENAME_CARD_TITLE, texts.RENAME_CARD_PROMPT, text=card.title
        )
        if accepted and name.strip():
            self._change(lambda: self._library.rename_card(card, name))

    def _turn_selected(self, turns: int, _checked: bool = False) -> None:
        self._turn(self._selected_cards(), turns)

    def _turn(self, cards: list[Card], turns: int) -> None:
        library = self._library

        def work() -> None:
            for card in cards:
                service.turn_card(library, card, turns)

        def done(_result=None) -> None:
            for card in cards:
                self.pictures.forget(card.id)
            if library is self._library:
                self.refresh()

        def failed(error: Exception) -> None:
            done()
            show_error(self, texts.SAVE_ERROR.format(error=error))

        self._tasks.run(work, done, failed)

    def _delete(self, cards: list[Card]) -> None:
        if not ask(self, texts.delete_cards(len(cards)), texts.DELETE_CONFIRM):
            return

        def delete() -> None:
            for card in cards:
                self._library.delete_card(card)
                self.pictures.forget(card.id)

        self._change(delete)

    # Sheet --------------------------------------------------------------

    def _settings_changed(self) -> None:
        self._save_timer.start()
        self._timer.start()

    def _save_settings(self) -> None:
        self._save_timer.stop()
        if self._library:
            try:
                self._library.save_data()
            except OSError as error:
                self.message.emit(texts.SAVE_ERROR.format(error=error))

    def _counts_changed(self, counts: dict[str, int]) -> None:
        self._counts = counts

    def _items(self) -> list[SheetItem]:
        return [
            SheetItem(card.id, *card.size_mm, self._counts.get(card.id, 1))
            for card in self._selected_cards()
        ]

    def _compute(self) -> None:
        self._version += 1
        version = self._version
        items, settings = self._items(), self.panel.settings.model_copy()
        self.panel.set_ready(False)
        self._layout_tasks.run(
            lambda: arrange(items, settings) if version == self._version else None,
            lambda result: self._show_result(version, result),
        )

    def _show_result(self, version: int, result: LayoutResult | None) -> None:
        if version != self._version or result is None:
            return
        self._result = result
        self._index = min(self._index, max(0, len(result.sheets) - 1))
        cards = self._selected_cards()
        counts = result.counts if self.panel.settings.fill else Counter(self._counts)
        self.panel.show_counts(cards, counts)
        self.panel.set_ready(bool(result.sheets))
        self._show_sheet()

    def _turn_page(self, by: int, _checked: bool = False) -> None:
        self._index = max(0, min(len(self._result.sheets) - 1, self._index + by))
        self._show_sheet()

    def _show_sheet(self) -> None:
        s = self.panel.settings
        sheets = self._result.sheets
        sheet = sheets[self._index] if sheets else None
        paper = (s.paper_width_mm, s.paper_height_mm)
        self.view.show_sheet(sheet, paper, self._library.cards, s.marks)
        notes = []
        if sheet:
            name = texts.paper_name(*paper)
            count = len(sheet.placements)
            self._info.setText(texts.sheet_info(count, name, sheet.used_share))
            rest = sum(len(item.placements) for item in sheets[1:])
            if rest and s.fill:
                first = set(sheets[0].counts)
                rest = len(set(self.grid.selected) - first - set(self._result.too_large))
            if rest:
                notes.append(texts.more_sheets(rest, len(sheets) - 1))
            if not marks_have_room(sheet):
                notes.append(texts.NO_ROOM_FOR_MARKS)
        else:
            self._info.setText("")
        if self._result.too_large:
            cards = self._library.cards
            titles = [cards[i].title for i in self._result.too_large if i in cards]
            notes.append(texts.too_large(titles))
        self._warning.setText("\n".join(notes))
        self._warning.setVisible(bool(notes))
        self._pager.setVisible(len(sheets) > 1)
        self._page_label.setText(texts.sheet_number(self._index + 1, len(sheets)))
        self._previous.setEnabled(self._index > 0)
        self._next.setEnabled(self._index < len(sheets) - 1)

    # Output -------------------------------------------------------------

    def _output(self) -> tuple[LayoutResult, dict[str, CardImage], SheetSettings]:
        cards = {
            card.id: CardImage(self._library.image_path(card), card.title, card.size_mm)
            for card in self._selected_cards()
        }
        return self._result, cards, self.panel.settings.model_copy()

    def save_pdf(self) -> None:
        s = self.panel.settings
        paper = texts.paper_name(s.paper_width_mm, s.paper_height_mm)
        proposal = texts.sheet_file_name(paper, date.today().isoformat())
        target = self._library.sheets / f"{proposal}.pdf"
        number = 2
        while target.exists():
            target = self._library.sheets / f"{proposal} ({number}).pdf"
            number += 1
        chosen, _ = QFileDialog.getSaveFileName(self, texts.SAVE_PDF, str(target), texts.PDF_FILTER)
        if chosen:
            path = Path(chosen)
            self.write_pdf(path if path.suffix.lower() == ".pdf" else Path(f"{chosen}.pdf"))

    def write_pdf(self, path: Path) -> None:
        result, cards, settings = self._output()

        def work() -> None:
            write_bytes_atomic(path, sheets_pdf(result.sheets, cards, settings, path.stem))
            if settings.cut_plan:
                plan = cut_plan_pdf(result.sheets, cards, _PLAN_TEXTS)
                name = f"{path.stem}{texts.PLAN_SUFFIX}.pdf"
                write_bytes_atomic(path.with_name(name), plan)

        self.message.emit(texts.WORKING_PDF)
        self._tasks.run(
            work,
            lambda _result: self.message.emit(texts.pdf_saved(path.name)),
            lambda error: show_error(self, texts.PDF_ERROR.format(error=error)),
        )

    def print_sheets(self) -> None:
        result, cards, settings = self._output()
        printer = choose_printer(self, settings, len(result.sheets))
        if not printer:
            return

        def failed(error: Exception) -> None:
            show_error(self, texts.PRINT_ERROR.format(error=error))

        def send(pdf: bytes) -> None:
            # Printers belong to the window thread, at least on macOS.
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                print_pdf(pdf, printer)
            except (OSError, PdfiumError) as error:
                QApplication.restoreOverrideCursor()
                failed(error)
            else:
                QApplication.restoreOverrideCursor()
                self.message.emit(texts.PRINT_SENT)

        self.message.emit(texts.WORKING_PRINT)
        self._tasks.run(lambda: sheets_pdf(result.sheets, cards, settings), send, failed)

    def finish(self) -> None:
        if self._save_timer.isActive():
            self._save_settings()
        self._layout_tasks.finish()
        self.pictures.finish()


_PLAN_TEXTS = CutPlanTexts("Schnittplan", texts.cut_plan_page, texts.cut_plan_line)
