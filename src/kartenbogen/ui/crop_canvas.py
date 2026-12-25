"""The scan with frames that can be moved, resized and removed."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QWidget

from kartenbogen.core.geometry import contains, corners, resize_from_corner
from kartenbogen.core.models import Frame
from kartenbogen.ui import texts, theme

MARGIN = 28
HANDLE = 13
LOUPE = 150
LOUPE_ZOOM = 1.6  # screen pixels per scan pixel


class CropCanvas(QWidget):
    selected = Signal(object)  # frame id or None
    edited = Signal()
    remove_requested = Signal()
    add_requested = Signal(float, float)

    def __init__(self) -> None:
        super().__init__()
        self._image: QImage | None = None
        self._scaled: QPixmap | None = None
        self._frames: list[Frame] = []
        self._selected: str | None = None
        self._text = texts.NO_SCANS
        self._drag: tuple[str, object] | None = None
        self._keyboard = False  # show the focus frame only for keyboard users
        self.setMinimumSize(300, 300)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAccessibleName(texts.NAV_CROP)

    def show_page(self, image: QImage | None, frames: list[Frame], text: str = "") -> None:
        self._image, self._frames, self._text = image, frames, text
        self._scaled = None
        self._drag = None
        self.update()

    def select(self, frame_id: str | None) -> None:
        self._selected = frame_id
        self.update()

    # Coordinates --------------------------------------------------------

    def _area(self) -> QRectF:
        width, height = self._image.width(), self._image.height()
        scale = min((self.width() - 2 * MARGIN) / width, (self.height() - 2 * MARGIN) / height)
        area = QRectF(0, 0, width * scale, height * scale)
        area.moveCenter(QRectF(self.rect()).center())
        return area

    def _scale(self) -> float:
        return self._area().width() / self._image.width()

    def _to_screen(self, point: tuple[float, float]) -> QPointF:
        area, scale = self._area(), self._scale()
        return QPointF(area.x() + point[0] * scale, area.y() + point[1] * scale)

    def _to_page(self, point: QPointF) -> tuple[float, float]:
        area, scale = self._area(), self._scale()
        return ((point.x() - area.x()) / scale, (point.y() - area.y()) / scale)

    def _outline(self, frame: Frame) -> QPolygonF:
        return QPolygonF([self._to_screen(point) for point in corners(frame)])

    def _current(self) -> Frame | None:
        return next((f for f in self._frames if f.id == self._selected), None)

    # Painting -----------------------------------------------------------

    def resizeEvent(self, _event) -> None:  # noqa: N802
        self._scaled = None

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if not self._image:
            painter.setFont(theme.font(16))
            painter.setPen(QColor(theme.TEXT))
            area = self.rect().adjusted(80, 40, -80, -40)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, int(flags), self._text)
            return

        area = self._area()
        ratio = self.devicePixelRatioF()
        if self._scaled is None:
            size = (area.size() * ratio).toSize()
            self._scaled = QPixmap.fromImage(
                self._image.scaled(
                    size,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        painter.drawPixmap(area, self._scaled, QRectF(self._scaled.rect()))

        current = self._current()
        if current:
            dim = QPainterPath()
            dim.addRect(area)
            hole = QPainterPath()
            hole.addPolygon(self._outline(current))
            hole.closeSubpath()
            painter.fillPath(dim.subtracted(hole), theme.SCAN_DIM)
        for frame in self._frames:
            self._paint_frame(painter, frame, frame is current)
        if self._drag and current:
            self._paint_loupe(painter, current)
        if self.hasFocus() and self._keyboard and not self._drag:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.SELECTION), 2, Qt.PenStyle.DotLine))
            painter.drawRect(area.adjusted(-5, -5, 5, 5))

    def _paint_frame(self, painter: QPainter, frame: Frame, active: bool) -> None:
        outline = self._outline(frame)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if active:
            painter.setPen(QPen(QColor(theme.SELECTION), 3))
        else:
            # White below the dashes keeps the frame visible on any picture.
            painter.setPen(QPen(QColor(255, 255, 255, 190), 3))
            painter.drawPolygon(outline)
            painter.setPen(QPen(QColor(theme.SELECTION), 2, Qt.PenStyle.DashLine))
        painter.drawPolygon(outline)
        if active:
            painter.setPen(QPen(QColor(theme.SELECTION), 2))
            painter.setBrush(QColor(theme.SURFACE))
            for point in outline:
                painter.drawRect(
                    QRectF(point.x() - HANDLE / 2, point.y() - HANDLE / 2, HANDLE, HANDLE)
                )
        badge = self._badge(frame)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(theme.PRIMARY if active else theme.SURFACE))
        painter.drawEllipse(badge)
        painter.setPen(QColor(theme.TEXT_ON_DARK if active else theme.TEXT))
        painter.setFont(theme.font(15, 700))
        number = str(self._frames.index(frame) + 1)
        text = number if frame.certain else f"{number}?"
        painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)

    def _badge(self, frame: Frame) -> QRectF:
        x = min(p.x() for p in self._outline(frame))
        y = min(p.y() for p in self._outline(frame))
        return QRectF(x + 12, y + 12, 30, 30)

    def _paint_loupe(self, painter: QPainter, frame: Frame) -> None:
        """Show the dragged corner enlarged."""
        corner = self._drag[1] if self._drag[0] == "corner" else 0
        points = corners(frame)
        center = points[corner]
        at = self._to_screen(center)
        # Next to the corner, on the side where more room is.
        dx = -LOUPE - 24 if at.x() > self.width() / 2 else 24
        dy = -LOUPE - 24 if at.y() > self.height() / 2 else 24
        box = QRectF(at.x() + dx, at.y() + dy, LOUPE, LOUPE)
        painter.save()
        shape = QPainterPath()
        shape.addRoundedRect(box, 12, 12)
        painter.setClipPath(shape)
        painter.fillRect(box, QColor(theme.TEXT))
        painter.translate(box.center())
        painter.scale(LOUPE_ZOOM, LOUPE_ZOOM)
        painter.translate(-center[0], -center[1])
        reach = LOUPE / LOUPE_ZOOM / 2 + 2
        source = QRectF(center[0] - reach, center[1] - reach, 2 * reach, 2 * reach)
        painter.drawImage(source, self._image, source)
        pen = QPen(QColor(theme.SELECTION), 2)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF([QPointF(*point) for point in points]))
        painter.restore()
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(theme.SURFACE), 3))
        painter.drawRoundedRect(box, 12, 12)

    # Interaction --------------------------------------------------------

    def _handle_at(self, point: QPointF) -> int | None:
        current = self._current()
        if not current:
            return None
        for i, corner in enumerate(self._outline(current)):
            if abs(corner.x() - point.x()) <= HANDLE and abs(corner.y() - point.y()) <= HANDLE:
                return i
        return None

    def _frame_at(self, point: QPointF) -> Frame | None:
        current = self._current()
        page = self._to_page(point)
        # Badges first: they stay reachable where frames overlap.
        for frame in self._frames:
            if self._badge(frame).contains(point):
                return frame
        if current and contains(current, page):
            return current
        return next((f for f in reversed(self._frames) if contains(f, page)), None)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self._image or event.button() != Qt.MouseButton.LeftButton:
            return
        self._keyboard = False
        point = event.position()
        handle = self._handle_at(point)
        if handle is not None:
            self._drag = ("corner", handle)
            self.update()
            return
        frame = self._frame_at(point)
        self.selected.emit(frame.id if frame else None)
        if frame:
            x, y = self._to_page(point)
            self._drag = ("move", (x - frame.center_px[0], y - frame.center_px[1]))
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._image:
            self.unsetCursor()
            return
        point = event.position()
        frame = self._current()
        if self._drag and frame:
            page = self._to_page(point)
            if self._drag[0] == "corner":
                resize_from_corner(frame, self._drag[1], page)
            else:
                offset = self._drag[1]
                self._place(frame, page[0] - offset[0], page[1] - offset[1])
            self.edited.emit()
            self.update()
            return
        handle = self._handle_at(point)
        if handle is not None:
            shapes = (Qt.CursorShape.SizeFDiagCursor, Qt.CursorShape.SizeBDiagCursor)
            self.setCursor(shapes[handle % 2])
        elif self._frame_at(point):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.unsetCursor()

    def mouseReleaseEvent(self, _event) -> None:  # noqa: N802
        self._drag = None
        self.update()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if self._image and not self._frame_at(event.position()):
            self.add_requested.emit(*self._to_page(event.position()))

    def _place(self, frame: Frame, x: float, y: float) -> None:
        frame.center_px = (
            max(0.0, min(float(self._image.width()), x)),
            max(0.0, min(float(self._image.height()), y)),
        )

    def focusInEvent(self, event) -> None:  # noqa: N802
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self._keyboard = True
        self.update()

    def focusOutEvent(self, _event) -> None:  # noqa: N802
        self.update()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        frame = self._current()
        step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
        moves = {
            Qt.Key.Key_Left: (-step, 0),
            Qt.Key.Key_Right: (step, 0),
            Qt.Key.Key_Up: (0, -step),
            Qt.Key.Key_Down: (0, step),
        }
        if frame and event.key() in moves:
            dx, dy = moves[event.key()]
            self._place(frame, frame.center_px[0] + dx, frame.center_px[1] + dy)
            self.edited.emit()
            self.update()
        elif frame and event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.remove_requested.emit()
        elif self._frames and event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return):
            index = self._frames.index(frame) + 1 if frame else 0
            self.selected.emit(self._frames[index % len(self._frames)].id)
        else:
            super().keyPressEvent(event)
