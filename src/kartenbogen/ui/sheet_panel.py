"""Paper, cut marks, distances and number of copies."""

from collections import Counter

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QCheckBox, QFrame, QVBoxLayout, QWidget

from kartenbogen.core.formats import PAPER_FORMATS, paper_for_size
from kartenbogen.core.models import Card, MarkStyle, SheetSettings
from kartenbogen.core.units import format_cm
from kartenbogen.ui import texts, theme
from kartenbogen.ui.widgets import (
    Choice,
    SizeFields,
    ValueSlider,
    button,
    clear_layout,
    column,
    label,
    row,
    scroll_area,
)


class SheetPanel(QFrame):
    settings_changed = Signal()
    counts_changed = Signal(dict)
    print_requested = Signal()
    save_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("panel")
        self.setFixedWidth(theme.SHEET_PANEL_WIDTH)
        self.settings = SheetSettings()
        self._counts: dict[str, int] = {}
        self._cards: list[Card] = []

        self.papers = Choice([(p.id, p.name) for p in PAPER_FORMATS], self, "tight")
        self.papers.chosen.connect(self._choose_paper)
        self.orientation = Choice([(False, texts.PORTRAIT), (True, texts.LANDSCAPE)], self)
        self.orientation.chosen.connect(self._choose_orientation)
        self.size_fields = SizeFields(50, 2000)
        self.size_fields.entered.connect(self._set_paper)
        self.marks = Choice(
            [
                (MarkStyle.CORNERS, texts.MARKS_CORNERS),
                (MarkStyle.DASHED, texts.MARKS_DASHED),
            ],
            self,
        )
        self.marks.chosen.connect(lambda value: self._set("marks", value))
        self.margin = ValueSlider(texts.MARGIN, 0, 20, 0.5, texts.millimetres)
        self.margin.changed.connect(lambda value: self._set("margin_mm", value))
        self.gap = ValueSlider(texts.GAP, 0, 10, 0.5, texts.millimetres)
        self.gap.changed.connect(lambda value: self._set("gap_mm", value))
        self.bleed = ValueSlider(texts.BLEED, 0, 5, 0.5, texts.millimetres)
        self.bleed.setToolTip(texts.BLEED_TIP)
        self.bleed.changed.connect(lambda value: self._set("bleed_mm", value))
        self.fill = self._check(texts.FILL_SHEET, "fill")
        self.scale_bar = self._check(texts.SCALE_BAR, "scale_bar", texts.SCALE_BAR_TIP)
        self.cut_plan = self._check(texts.CUT_PLAN, "cut_plan", texts.CUT_PLAN_TIP)

        content = QWidget()
        body = column(22, (18, 22, 18, 18))
        paper = column(10)
        paper.addWidget(label(texts.PAPER, "section"))
        paper.addLayout(row(*self.papers.widgets()))
        paper.addLayout(row(*self.orientation.widgets()))
        paper.addWidget(self.size_fields)
        body.addLayout(paper)
        marks = column(8)
        marks.addWidget(label(texts.MARKS, "section"))
        for item in self.marks.widgets():
            marks.addWidget(item)
        body.addLayout(marks)
        distances = column(10)
        for slider in (self.margin, self.gap, self.bleed):
            distances.addWidget(slider)
        body.addLayout(distances)
        picked = column(8)
        picked.addWidget(label(texts.ON_SHEET, "section"))
        picked.addWidget(self.fill)
        self._rows = QVBoxLayout()
        self._rows.setSpacing(6)
        picked.addLayout(self._rows)
        body.addLayout(picked)
        body.addStretch(1)
        extras = column(8)
        extras.addWidget(self.scale_bar)
        extras.addWidget(self.cut_plan)
        body.addLayout(extras)
        content.setLayout(body)

        self.print_button = button(texts.PRINT)
        self.print_button.clicked.connect(self.print_requested)
        self.save_button = button(texts.SAVE_PDF, "main")
        self.save_button.clicked.connect(self.save_requested)
        actions = column(10, (18, 10, 18, 18))
        actions.addWidget(self.print_button)
        actions.addWidget(self.save_button)

        layout = column()
        layout.addWidget(scroll_area(content), 1)
        layout.addLayout(actions)
        self.setLayout(layout)
        self.set_ready(False)

    def _check(self, text: str, field: str, tip: str = "") -> QCheckBox:
        box = QCheckBox(text)
        box.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        box.setToolTip(tip)
        box.clicked.connect(lambda checked: self._set(field, checked))
        return box

    # Settings -----------------------------------------------------------

    def load(self, settings: SheetSettings) -> None:
        self.settings = settings
        self._show()

    def _show(self) -> None:
        s = self.settings
        paper = paper_for_size(s.paper_width_mm, s.paper_height_mm)
        self.papers.select(paper.id if paper else None)
        self.orientation.select(s.paper_width_mm > s.paper_height_mm)
        self.size_fields.set_texts(format_cm(s.paper_width_mm), format_cm(s.paper_height_mm))
        self.marks.select(s.marks)
        self.margin.set_value(s.margin_mm)
        self.gap.set_value(s.gap_mm)
        self.bleed.set_value(s.bleed_mm)
        self.fill.setChecked(s.fill)
        self.scale_bar.setChecked(s.scale_bar)
        self.cut_plan.setChecked(s.cut_plan)

    def _set(self, field: str, value: object) -> None:
        setattr(self.settings, field, value)
        self.settings_changed.emit()

    def _set_paper(self, width: float, height: float) -> None:
        self.settings.paper_width_mm = width
        self.settings.paper_height_mm = height
        self._show()
        self.settings_changed.emit()

    def _choose_paper(self, paper_id: str) -> None:
        paper = next(p for p in PAPER_FORMATS if p.id == paper_id)
        size = (paper.width_mm, paper.height_mm)
        if self.settings.paper_width_mm > self.settings.paper_height_mm:
            size = size[::-1]
        self._set_paper(*size)

    def _choose_orientation(self, landscape: bool) -> None:
        sides = sorted((self.settings.paper_width_mm, self.settings.paper_height_mm))
        self._set_paper(*(sides[::-1] if landscape else sides))

    # Cards on the sheet -------------------------------------------------

    def set_ready(self, ready: bool) -> None:
        self.print_button.setEnabled(ready)
        self.save_button.setEnabled(ready)

    def show_counts(self, cards: list[Card], counts: Counter[str]) -> None:
        self._counts = {card.id: counts.get(card.id, 0) for card in cards}
        if [c.id for c in cards] != [c.id for c in self._cards] or cards != self._cards:
            self._cards = [card.model_copy() for card in cards]
            clear_layout(self._rows)
            self._numbers = {}
            for card in cards:
                self._rows.addWidget(self._row(card))
        for card_id, number in self._numbers.items():
            number.setText(str(self._counts[card_id]))

    _numbers: dict = {}

    def _row(self, card: Card) -> QWidget:
        name = label()
        metrics = QFontMetrics(theme.font(15))
        name.setText(metrics.elidedText(card.title, Qt.TextElideMode.ElideRight, 102))
        name.setToolTip(card.title)
        number = label(name="value")
        number.setAlignment(Qt.AlignmentFlag.AlignCenter)
        number.setFixedWidth(24)
        self._numbers[card.id] = number
        less, more = button("−", "step"), button("+", "step")
        less.setAccessibleName(f"{card.title}: −1")
        more.setAccessibleName(f"{card.title}: +1")
        less.clicked.connect(lambda: self._step(card.id, -1))
        more.clicked.connect(lambda: self._step(card.id, 1))
        layout = row(name, spacing=2)
        layout.addStretch(1)
        for item in (less, number, more):
            layout.addWidget(item)
        widget = QWidget()
        widget.setLayout(layout)
        return widget

    def _step(self, card_id: str, by: int) -> None:
        """Changing one number switches to fixed counts."""
        self._counts[card_id] = max(0, min(999, self._counts.get(card_id, 0) + by))
        self._numbers[card_id].setText(str(self._counts[card_id]))
        self.settings.fill = False
        self.fill.setChecked(False)
        self.counts_changed.emit(dict(self._counts))
        self.settings_changed.emit()
