"""Preview of the print sheet."""

from PySide6.QtCore import QLineF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from kartenbogen.core.models import Card, MarkStyle
from kartenbogen.layout.marks import mark_lines
from kartenbogen.layout.pack import SheetLayout
from kartenbogen.ui import texts, theme
from kartenbogen.ui.pictures import CardPictures


class SheetView(QWidget):
    def __init__(self, pictures: CardPictures) -> None:
        super().__init__()
        self._pictures = pictures
        self._sheet: SheetLayout | None = None
        self._paper = (297.0, 420.0)
        self._cards: dict[str, Card] = {}
        self._marks = MarkStyle.CORNERS
        self.setMinimumSize(200, 200)
        pictures.ready.connect(lambda _id: self.update())

    def show_sheet(
        self,
        sheet: SheetLayout | None,
        paper: tuple[float, float],
        cards: dict[str, Card],
        marks: MarkStyle,
    ) -> None:
        self._sheet, self._paper, self._cards, self._marks = sheet, paper, cards, marks
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        width, height = self._paper
        margin = 26
        scale = min((self.width() - 2 * margin) / width, (self.height() - 2 * margin) / height)
        paper = QRectF(0, 0, width * scale, height * scale)
        paper.moveCenter(QRectF(self.rect()).center())
        painter.setPen(Qt.PenStyle.NoPen)
        for spread in range(12, 0, -2):
            painter.setBrush(theme.shadow(0.028))
            around = paper.adjusted(-spread, 4 - spread, spread, 4 + spread)
            painter.drawRoundedRect(around, spread, spread)
        painter.fillRect(paper, QColor(theme.SURFACE))

        if not self._sheet:
            painter.setPen(QColor(theme.TEXT))
            painter.setFont(theme.font(16))
            area = paper.adjusted(20, 20, -20, -20)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, int(flags), texts.CHOOSE_CARDS)
            return

        painter.setClipRect(paper)
        painter.translate(paper.topLeft())
        painter.scale(scale, scale)
        bleed = self._sheet.bleed
        for placement in self._sheet.placements:
            card = self._cards.get(placement.key)
            picture = self._pictures.get(card) if card else None
            rect = placement.rect
            target = QRectF(rect.x, rect.y, rect.width, rect.height)
            if not picture:
                painter.fillRect(target, QColor(theme.CHIP))
                continue
            painter.save()
            painter.translate(target.center())
            wide = card.size_mm[0] > card.size_mm[1]
            if wide != (rect.width > rect.height):
                painter.rotate(-90)
            w, h = card.size_mm
            if bleed:
                # Only a hint of the bleed: the PDF mirrors the edge of the picture.
                painter.setOpacity(0.55)
                full = QRectF(-w / 2 - bleed, -h / 2 - bleed, w + 2 * bleed, h + 2 * bleed)
                painter.drawPixmap(full, picture, QRectF(picture.rect()))
                painter.setOpacity(1)
            painter.drawPixmap(QRectF(-w / 2, -h / 2, w, h), picture, QRectF(picture.rect()))
            painter.restore()

        pen = QPen(QColor("#111111"), 1)
        pen.setCosmetic(True)
        if self._marks is MarkStyle.DASHED:
            pen.setDashPattern([4, 3])
        painter.setPen(pen)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.drawLines([QLineF(*line) for line in mark_lines(self._sheet, self._marks)])
