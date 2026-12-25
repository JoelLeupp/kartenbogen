"""Format, straightening and preview of the selected frame."""

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from kartenbogen.core.geometry import effective_dpi
from kartenbogen.core.models import CardFormat, Frame
from kartenbogen.core.units import format_size_cm
from kartenbogen.imaging.crop import crop_card
from kartenbogen.ui import texts, theme
from kartenbogen.ui.pictures import to_qimage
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

MAX_ANGLE = 15


class _Preview(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("previewBox")
        self.setMinimumHeight(170)
        self._image: QImage | None = None

    def show_image(self, image: QImage | None) -> None:
        self._image = image
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self._image:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        room = QRectF(self.rect()).adjusted(16, 14, -16, -14)
        size = self._image.size().toSizeF()
        size.scale(room.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRectF(room.topLeft(), size)
        target.moveCenter(room.center())
        painter.setPen(Qt.PenStyle.NoPen)
        for spread in (6, 4, 2):
            painter.setBrush(theme.shadow(0.05))
            painter.drawRoundedRect(target.adjusted(-spread, 0, spread, spread + 2), 5, 5)
        painter.fillRect(target, QColor(theme.SURFACE))
        painter.drawImage(target, self._image)


class CropPanel(QFrame):
    format_chosen = Signal(object, bool)  # CardFormat, landscape
    size_entered = Signal(float, float)
    angle_changed = Signal(float)
    turn_requested = Signal()
    save_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("panel")
        self.setFixedWidth(theme.CROP_PANEL_WIDTH)
        self._formats: list[CardFormat] = []
        self._buttons: dict[str, QPushButton] = {}
        self._format_id: str | None = None

        self._list = QVBoxLayout()
        self._list.setSpacing(8)
        self.custom = button(texts.CUSTOM_SIZE, checkable=True)
        self.custom.setStyleSheet("text-align: left; min-height: 46px;")
        self.custom.toggled.connect(self._toggle_custom)
        self.size_fields = SizeFields(10, 1000)
        self.size_fields.entered.connect(self.size_entered)
        self.apply = button(texts.APPLY)
        self.apply.clicked.connect(self.size_fields.submit)
        self.size_fields.hide()
        self.apply.hide()
        self.orientation = Choice([(True, texts.LANDSCAPE), (False, texts.PORTRAIT)], self)
        self.orientation.chosen.connect(self._choose_orientation)
        self.angle = ValueSlider(texts.STRAIGHTEN, -MAX_ANGLE, MAX_ANGLE, 0.1, texts.degrees)
        self.angle.changed.connect(self.angle_changed)
        self.preview = _Preview()
        self.warning = label(name="warning", wrap=True)
        self.warning.hide()
        self.turn = button(texts.TURN_IMAGE)
        self.turn.clicked.connect(self.turn_requested)
        self.save = button(texts.save_cards(0), "main")
        self.save.clicked.connect(self.save_requested)

        content = QWidget()
        body = column(16, (20, 24, 20, 12))
        body.addWidget(label(texts.CHOOSE_FORMAT, "title"))
        formats = column(8)
        formats.addLayout(self._list)
        formats.addWidget(self.custom)
        formats.addWidget(self.size_fields)
        formats.addWidget(self.apply)
        formats.addLayout(row(*self.orientation.widgets()))
        body.addLayout(formats)
        body.addWidget(self.angle)
        body.addWidget(self.preview, 1)
        body.addWidget(self.warning)
        content.setLayout(body)
        actions = column(10, (20, 4, 20, 18))
        actions.addWidget(self.turn)
        actions.addWidget(self.save)
        layout = column()
        layout.addWidget(scroll_area(content), 1)
        layout.addLayout(actions)
        self.setLayout(layout)

    def set_formats(self, formats: list[CardFormat]) -> None:
        self._formats = list(formats)
        clear_layout(self._list)
        self._buttons = {}
        for item in formats:
            entry = button("", checkable=True)
            entry.setMinimumHeight(48)
            size = format_size_cm(item.width_mm, item.height_mm)
            entry.setAccessibleName(f"{item.name}, {size}")
            # A button has one text, so name and size are labels on top of it.
            inner = QHBoxLayout(entry)
            inner.setContentsMargins(14, 0, 14, 0)
            name, dimensions = label(item.name), label(size)
            for part in (name, dimensions):
                part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            inner.addWidget(name)
            inner.addStretch(1)
            inner.addWidget(dimensions)
            entry.toggled.connect(lambda on, parts=(name, dimensions): self._color_entry(parts, on))
            self._color_entry((name, dimensions), False)
            entry.clicked.connect(lambda _=False, i=item: self._choose_format(i))
            self._buttons[item.id] = entry
            self._list.addWidget(entry)
        self._mark_format()

    @staticmethod
    def _color_entry(parts, active: bool) -> None:
        color = theme.TEXT_ON_DARK if active else theme.TEXT
        for part, weight in zip(parts, (700, 500), strict=True):
            part.setStyleSheet(f"color: {color}; font-weight: {weight}; background: transparent;")

    def _mark_format(self) -> None:
        for format_id, entry in self._buttons.items():
            entry.setChecked(format_id == self._format_id)

    def _toggle_custom(self, visible: bool) -> None:
        self.size_fields.setVisible(visible)
        self.apply.setVisible(visible)
        if visible:
            self.size_fields.width_field.setFocus()

    def _landscape(self) -> bool:
        return not self.orientation.buttons_by_value[False].isChecked()

    def _choose_format(self, item: CardFormat) -> None:
        self._mark_format()  # the frame decides what is shown as chosen
        self.format_chosen.emit(item, self._landscape())

    def _choose_orientation(self, landscape: bool) -> None:
        item = next((f for f in self._formats if f.id == self._format_id), None)
        if item:
            self.format_chosen.emit(item, landscape)

    def show_frame(self, frame: Frame | None, count: int) -> None:
        self._format_id = frame.format_id if frame else None
        self._mark_format()
        self.orientation.select(frame.size_mm[0] >= frame.size_mm[1] if frame else True)
        for item in [*self.orientation.widgets(), self.angle, self.turn]:
            item.setEnabled(frame is not None)
        self.angle.set_value(frame.angle_deg if frame else 0)
        self.save.setText(texts.save_cards(count))
        self.save.setEnabled(count > 0)
        dpi = effective_dpi(frame) if frame else 300
        self.warning.setVisible(dpi < 290)
        if dpi < 290:
            self.warning.setText(texts.low_resolution(frame, dpi))

    def show_preview(self, pixels: np.ndarray | None, frame: Frame | None, inset: float) -> None:
        if pixels is None or frame is None:
            self.preview.show_image(None)
            return
        self.preview.show_image(to_qimage(crop_card(pixels, frame, inset, max_side=480)))
