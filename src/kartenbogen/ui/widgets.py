"""Small building blocks shared by both screens."""

from collections.abc import Iterable

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from kartenbogen.core.units import parse_cm
from kartenbogen.ui import texts, theme


def button(text: str, kind: str = "", checkable: bool = False) -> QPushButton:
    result = QPushButton(text)
    if kind:
        result.setProperty("kind", kind)
    result.setCheckable(checkable)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    # Reachable with Tab, but a click does not leave a focus frame behind.
    result.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return result


def label(text: str = "", name: str = "", wrap: bool = False) -> QLabel:
    result = QLabel(text)
    result.setObjectName(name)
    result.setWordWrap(wrap)
    result.setTextFormat(Qt.TextFormat.PlainText)
    return result


def column(spacing: int = 0, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> QVBoxLayout:
    result = QVBoxLayout()
    result.setSpacing(spacing)
    result.setContentsMargins(*margins)
    return result


def row(*widgets: QWidget, spacing: int = 6) -> QHBoxLayout:
    result = QHBoxLayout()
    result.setSpacing(spacing)
    result.setContentsMargins(0, 0, 0, 0)
    for widget in widgets:
        result.addWidget(widget)
    return result


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget:
            widget.hide()
            widget.deleteLater()


def scroll_area(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidget(content)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return area


def set_invalid(field: QLineEdit, invalid: bool) -> None:
    field.setProperty("invalid", invalid)
    field.style().unpolish(field)
    field.style().polish(field)


def ask(parent: QWidget, text: str, action: str) -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, texts.APP_NAME, text, parent=parent)
    accept = box.addButton(action, QMessageBox.ButtonRole.AcceptRole)
    cancel = box.addButton(texts.CANCEL, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(cancel)
    box.exec()
    return box.clickedButton() is accept


def show_error(parent: QWidget | None, text: str) -> None:
    box = QMessageBox(QMessageBox.Icon.Warning, texts.ERROR, text, parent=parent)
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    box.exec()


class Choice(QButtonGroup):
    """Buttons of which exactly one is pressed."""

    chosen = Signal(object)

    def __init__(self, options: Iterable[tuple[object, str]], parent: QWidget, kind: str = ""):
        super().__init__(parent)
        self.buttons_by_value: dict[object, QPushButton] = {}
        for value, text in options:
            item = button(text, kind, checkable=True)
            self.addButton(item)
            self.buttons_by_value[value] = item
            item.clicked.connect(lambda _=False, v=value: self.chosen.emit(v))

    def widgets(self) -> list[QPushButton]:
        return list(self.buttons_by_value.values())

    def select(self, value: object) -> None:
        """Show a value without a signal. None or an unknown value clears all."""
        self.setExclusive(False)
        for key, item in self.buttons_by_value.items():
            item.setChecked(key == value)
        self.setExclusive(True)


class ValueSlider(QWidget):
    """A slider with its name and value above."""

    changed = Signal(float)

    def __init__(self, title: str, low: float, high: float, step: float, show) -> None:
        super().__init__()
        self._step, self._show = step, show
        self._value = label(name="value")
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.slider.setRange(round(low / step), round(high / step))
        self.slider.setPageStep(max(1, round((high - low) / step / 10)))
        self.slider.setAccessibleName(title)
        self.slider.valueChanged.connect(self._moved)
        layout = column(3)
        head = row(label(title))
        head.addStretch(1)
        head.addWidget(self._value)
        layout.addLayout(head)
        layout.addWidget(self.slider)
        self.setLayout(layout)
        self._write()

    def _write(self) -> None:
        self._value.setText(self._show(self.value()))

    def _moved(self) -> None:
        self._write()
        self.changed.emit(self.value())

    def value(self) -> float:
        return round(self.slider.value() * self._step, 4)

    def set_value(self, value: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(round(value / self._step))
        self.slider.blockSignals(False)
        self._write()


class SizeFields(QWidget):
    """Width and height in cm. Accepts comma and point."""

    entered = Signal(float, float)  # millimetres

    def __init__(self, minimum_mm: float, maximum_mm: float) -> None:
        super().__init__()
        self._limits = (minimum_mm, maximum_mm)
        self.width_field, self.height_field = QLineEdit(), QLineEdit()
        for field in (self.width_field, self.height_field):
            field.setAlignment(Qt.AlignmentFlag.AlignCenter)
            field.setMinimumWidth(40)
            field.returnPressed.connect(self.submit)
        layout = row(self.width_field, label("×"), self.height_field, label("cm"))
        self.setLayout(layout)

    def set_texts(self, width: str, height: str) -> None:
        self.width_field.setText(width)
        self.height_field.setText(height)
        for field in (self.width_field, self.height_field):
            set_invalid(field, False)

    def submit(self) -> None:
        values = []
        for field in (self.width_field, self.height_field):
            value = parse_cm(field.text())
            valid = value is not None and self._limits[0] <= value <= self._limits[1]
            set_invalid(field, not valid)
            if valid:
                values.append(value)
        if len(values) == 2:
            self.entered.emit(*values)


class FlowLayout(QLayout):
    """Places widgets in rows and wraps like text."""

    def __init__(self, spacing: int = 6) -> None:
        super().__init__()
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._place(QRect(0, 0, width, 0), False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._place(rect, True)

    def _place(self, rect: QRect, apply: bool) -> int:
        x, y, height = rect.x(), rect.y(), 0
        for item in self._items:
            # Layout items report no size while their widget is still hidden.
            size = item.widget().sizeHint()
            if x > rect.x() and x + size.width() > rect.right() + 1:
                x, y, height = rect.x(), y + height + self.spacing(), 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), size))
            x += size.width() + self.spacing()
            height = max(height, size.height())
        return y + height - rect.y()


class SideItem(QAbstractButton):
    """A label with its number of cards, in the sidebar."""

    def __init__(self, name: str, count: int) -> None:
        super().__init__()
        self.count = count
        self.setText(name)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setFixedHeight(37)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(name)
        self.setAccessibleName(f"{name}, {texts.cards(count)}")

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(120, 37)

    def enterEvent(self, event) -> None:  # noqa: N802
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_side_background(painter, self)
        painter.setFont(theme.font(15, 600))
        painter.setPen(QColor(theme.TEXT_ON_DARK))
        area = self.rect().adjusted(14, 0, -14, 0)
        number = str(self.count)
        metrics = QFontMetrics(painter.font())
        room = area.width() - metrics.horizontalAdvance(number) - 10
        name = metrics.elidedText(self.text(), Qt.TextElideMode.ElideRight, room)
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
        painter.drawText(area, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, number)


class ScanItem(QAbstractButton):
    """A page of a scan with a small picture, in the sidebar."""

    def __init__(self, picture: QPixmap, title: str, page: str, status: str) -> None:
        super().__init__()
        self._picture, self._lines = picture, (title, page, status)
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setFixedHeight(76)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(title)
        self.setAccessibleName(", ".join(self._lines))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(120, 76)

    def enterEvent(self, event) -> None:  # noqa: N802
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        draw_side_background(painter, self)
        frame = QRect(8, 8, 44, 60)
        painter.fillRect(frame, QColor(theme.SURFACE))
        if not self._picture.isNull():
            size = self._picture.size().scaled(
                frame.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding
            )
            painter.save()
            painter.setClipRect(frame)
            painter.drawPixmap(QRect(frame.topLeft(), size), self._picture)
            painter.restore()
        painter.setPen(QColor(theme.TEXT_ON_DARK))
        room = self.width() - 62 - 8
        for i, line in enumerate(self._lines):
            painter.setFont(theme.font(14, 700 if i == 0 else 400))
            text = QFontMetrics(painter.font()).elidedText(line, Qt.TextElideMode.ElideRight, room)
            painter.drawText(62, 25 + i * 19, text)


def draw_side_background(painter: QPainter, item: QAbstractButton) -> None:
    area = item.rect()
    if item.isChecked() or item.underMouse():
        painter.setPen(Qt.PenStyle.NoPen)
        color = QColor(theme.PRIMARY_LIGHT)
        if not item.isChecked():
            color.setAlpha(110)
        painter.setBrush(color)
        painter.drawRoundedRect(area, 10, 10)
    if item.hasFocus():
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(theme.ACCENT), 3))
        painter.drawRoundedRect(area.adjusted(2, 2, -2, -2), 9, 9)


class Toast(QLabel):
    """A short message at the top of the window that disappears again."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show_message(self, text: str) -> None:
        self.setText(text)
        self.ensurePolished()
        wanted = self.fontMetrics().horizontalAdvance(text) + 44
        width = min(wanted, 560)
        self.setFixedWidth(width)
        self.setFixedHeight(self.heightForWidth(width))
        self.place()
        self.show()
        self.raise_()
        self._timer.start(max(4000, 60 * len(text)))

    def place(self) -> None:
        parent = self.parentWidget()
        self.move((parent.width() - self.width()) // 2, 16)
