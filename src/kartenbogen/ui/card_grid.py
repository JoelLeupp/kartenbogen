"""Cards grouped by label. One widget paints all of them, so 500 cards scroll smoothly."""

from dataclasses import dataclass

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QScrollArea, QToolTip, QWidget

from kartenbogen.core.models import Card
from kartenbogen.ui import texts, theme
from kartenbogen.ui.pictures import CardPictures

SCALE = 0.8  # screen pixels per millimetre: cards keep their relative size
GAP = 16
PADDING = 20
HEADER = 38
GROUP_SPACE = 24
MIN_SIDE = 24


@dataclass
class _Cell:
    rect: QRect
    card: Card


@dataclass
class _Header:
    rect: QRect
    title: str
    cards: list[Card]
    action: QRect


class CardGrid(QWidget):
    selection_changed = Signal()
    menu_requested = Signal(str, QPoint)

    def __init__(self, pictures: CardPictures) -> None:
        super().__init__()
        self._pictures = pictures
        self._groups: list[tuple[str, list[Card]]] = []
        self._cells: list[_Cell] = []
        self._headers: list[_Header] = []
        self._height = 0
        self._current = 0
        self._keyboard = False  # show the focus frame only for keyboard users
        self._anchor: int | None = None
        self._empty_text = ""
        self.selected: list[str] = []  # in the order of selection
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.NAV_SHEET)
        pictures.ready.connect(self._picture_ready)

    # Content ------------------------------------------------------------

    def set_groups(self, groups: list[tuple[str, list[Card]]], empty_text: str) -> None:
        self._groups = groups
        self._empty_text = empty_text
        self._anchor = None
        self._arrange()

    def set_selected(self, ids: list[str]) -> None:
        self.selected = list(ids)
        self.update()

    def cards(self) -> list[Card]:
        return [cell.card for cell in self._cells]

    def _arrange(self) -> None:
        self._cells, self._headers = [], []
        width = max(self.width(), 200)
        metrics = QFontMetrics(theme.font(14, 600))
        y = PADDING
        for title, cards in self._groups:
            action_width = metrics.horizontalAdvance(texts.SELECT_NONE) + 12
            self._headers.append(
                _Header(
                    QRect(PADDING, y, width - 2 * PADDING - action_width, 26),
                    title,
                    cards,
                    QRect(width - PADDING - action_width, y, action_width, 26),
                )
            )
            y += HEADER
            line: list[_Cell] = []
            x = PADDING
            for card in cards:
                size = self._size(card, width - 2 * PADDING)
                if line and x + size.width() > width - PADDING + 1:
                    y = self._finish_line(line, y)
                    line, x = [], PADDING
                line.append(_Cell(QRect(QPoint(x, y), size), card))
                x += size.width() + GAP
            if line:
                y = self._finish_line(line, y)
            y += GROUP_SPACE - GAP
        self._height = y + PADDING
        self._current = min(self._current, max(0, len(self._cells) - 1))
        self.setMinimumHeight(self._height)
        self.updateGeometry()
        self.update()

    def _finish_line(self, line: list[_Cell], y: int) -> int:
        bottom = y + max(cell.rect.height() for cell in line)
        for cell in line:
            cell.rect.moveTop(bottom - cell.rect.height())
        self._cells += line
        return bottom + GAP

    @staticmethod
    def _size(card: Card, limit: int) -> QSize:
        width, height = (max(side * SCALE, MIN_SIDE) for side in card.size_mm)
        factor = min(1.0, limit / width, 320 / height)
        return QSize(round(width * factor), round(height * factor))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(theme.CARDS_WIDTH, self._height)

    def resizeEvent(self, event) -> None:  # noqa: N802
        if event.size().width() != event.oldSize().width():
            self._arrange()

    def _picture_ready(self, card_id: str) -> None:
        for cell in self._cells:
            if cell.card.id == card_id:
                self.update(cell.rect)

    # Painting -----------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if not self._cells:
            painter.setFont(theme.font(16))
            painter.setPen(QColor(theme.TEXT))
            area = self.rect().adjusted(30, 60, -30, -30)
            flags = Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, int(flags), self._empty_text)
        visible = event.rect()
        for header in self._headers:
            if header.rect.united(header.action).intersects(visible):
                self._paint_header(painter, header)
        chosen = set(self.selected)
        for i, cell in enumerate(self._cells):
            if cell.rect.adjusted(-8, -14, 16, 8).intersects(visible):
                self._paint_card(painter, cell, cell.card.id in chosen)
                if self.hasFocus() and self._keyboard and i == self._current:
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.setPen(QPen(QColor(theme.PRIMARY), 2, Qt.PenStyle.DotLine))
                    painter.drawRoundedRect(cell.rect.adjusted(-8, -8, 8, 8), 9, 9)

    def _paint_header(self, painter: QPainter, header: _Header) -> None:
        painter.setPen(QColor(theme.TEXT))
        painter.setFont(theme.font(20, 800))
        title = QFontMetrics(painter.font()).elidedText(
            header.title, Qt.TextElideMode.ElideRight, header.rect.width()
        )
        painter.drawText(header.rect, Qt.AlignmentFlag.AlignVCenter, title)
        if header.cards:
            painter.setFont(theme.font(14, 600))
            painter.setPen(QColor(theme.PRIMARY_LIGHT))
            text = texts.SELECT_NONE if self._all_selected(header) else texts.SELECT_ALL
            flags = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
            painter.drawText(header.action, flags, text)

    def _paint_card(self, painter: QPainter, cell: _Cell, selected: bool) -> None:
        rect = QRectF(cell.rect)
        if not selected:
            painter.setPen(Qt.PenStyle.NoPen)
            for spread, opacity in ((3, 0.05), (2, 0.07), (1, 0.10)):
                painter.setBrush(theme.shadow(opacity))
                around = rect.adjusted(-spread, 1 - spread, spread, 1 + spread)
                painter.drawRoundedRect(around, 4 + spread, 4 + spread)
        shape = QPainterPath()
        shape.addRoundedRect(rect, 4, 4)
        painter.fillPath(shape, QColor(theme.SURFACE))
        picture = self._pictures.get(cell.card)
        if picture:
            painter.save()
            painter.setClipPath(shape)
            painter.drawPixmap(rect, picture, QRectF(picture.rect()))
            painter.restore()
        if selected:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.SELECTION), 3))
            painter.drawRoundedRect(rect.adjusted(-4.5, -4.5, 4.5, 4.5), 8, 8)
            self._paint_check(painter, rect.topRight() + QPointF(-3, 3))

    @staticmethod
    def _paint_check(painter: QPainter, center: QPointF) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.SELECTION))
        painter.drawEllipse(center, 12, 12)
        pen = QPen(QColor(theme.SURFACE), 2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        x, y = center.x(), center.y()
        painter.drawPolyline(
            [QPointF(x - 4.5, y + 0.5), QPointF(x - 1.5, y + 3.5), QPointF(x + 4.5, y - 3.5)]
        )

    # Interaction --------------------------------------------------------

    def _all_selected(self, header: _Header) -> bool:
        chosen = set(self.selected)
        return all(card.id in chosen for card in header.cards)

    def _cell_at(self, point: QPoint) -> int | None:
        for i, cell in enumerate(self._cells):
            if cell.rect.adjusted(-4, -4, 4, 4).contains(point):
                return i
        return None

    def _header_at(self, point: QPoint) -> _Header | None:
        return next((h for h in self._headers if h.cards and h.action.contains(point)), None)

    def toggle(self, card_id: str) -> None:
        if card_id in self.selected:
            self.selected.remove(card_id)
        else:
            self.selected.append(card_id)
        self.update()
        self.selection_changed.emit()

    def _select(self, cards: list[Card], present: bool) -> None:
        ids = list(dict.fromkeys(card.id for card in cards))
        if present:
            self.selected += [i for i in ids if i not in self.selected]
        else:
            self.selected = [i for i in self.selected if i not in ids]
        self.update()
        self.selection_changed.emit()

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._keyboard = False
        point = event.position().toPoint()
        header = self._header_at(point)
        if header:
            self._select(header.cards, not self._all_selected(header))
            return
        index = self._cell_at(point)
        if index is None:
            return
        self._current = index
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier and self._anchor is not None:
            low, high = sorted((self._anchor, index))
            self._select([cell.card for cell in self._cells[low : high + 1]], True)
        else:
            self.toggle(self._cells[index].card.id)
        self._anchor = index

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        point = event.position().toPoint()
        index = self._cell_at(point)
        hand = index is not None or self._header_at(point) is not None
        self.setCursor(Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.ArrowCursor)
        if index is None:
            QToolTip.hideText()
        else:
            tip = texts.card_tip(self._cells[index].card)
            QToolTip.showText(event.globalPosition().toPoint(), tip, self, self._cells[index].rect)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        index = self._cell_at(event.pos())
        point = event.globalPos()
        if index is None and event.reason() == event.Reason.Keyboard and self._cells:
            index = self._current
            point = self.mapToGlobal(self._cells[index].rect.center())
        if index is not None:
            self._current = index
            self.menu_requested.emit(self._cells[index].card.id, point)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if not self._cells:
            super().keyPressEvent(event)
            return
        self._keyboard = True
        key = event.key()
        if key in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.toggle(self._cells[self._current].card.id)
        elif key == Qt.Key.Key_Left:
            self._move_to(self._current - 1)
        elif key == Qt.Key.Key_Right:
            self._move_to(self._current + 1)
        elif key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._move_line(1 if key == Qt.Key.Key_Down else -1)
        else:
            super().keyPressEvent(event)

    def _move_to(self, index: int) -> None:
        self._current = max(0, min(len(self._cells) - 1, index))
        area = self.parentWidget().parentWidget()
        if isinstance(area, QScrollArea):
            center = self._cells[self._current].rect.center()
            margin = self._cells[self._current].rect.height() // 2 + 50
            area.ensureVisible(center.x(), center.y(), 0, margin)
        self.update()

    def _move_line(self, direction: int) -> None:
        here = self._cells[self._current].rect
        lines = [
            (abs(c.rect.bottom() - here.bottom()), abs(c.rect.center().x() - here.center().x()), i)
            for i, c in enumerate(self._cells)
            if (c.rect.bottom() - here.bottom()) * direction > 0
        ]
        if lines:
            self._move_to(min(lines)[2])

    def focusInEvent(self, event) -> None:  # noqa: N802
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self._keyboard = True
        self.update()

    def focusOutEvent(self, _event) -> None:  # noqa: N802
        self.update()
