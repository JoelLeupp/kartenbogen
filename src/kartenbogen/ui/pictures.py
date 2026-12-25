"""Card pictures for the screen, loaded in the background."""

from collections import OrderedDict

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage, QPixmap

from kartenbogen import service
from kartenbogen.core.models import Card
from kartenbogen.storage.library import Library
from kartenbogen.ui.workers import Tasks

CACHE_SIZE = 400
SMALL_PX = 340


def to_qimage(pixels: np.ndarray) -> QImage:
    height, width = pixels.shape[:2]
    data = np.ascontiguousarray(pixels)
    image = QImage(data.data, width, height, 3 * width, QImage.Format.Format_RGB888)
    return image.copy()  # own the memory


class CardPictures(QObject):
    """Small pictures of cards. Returns nothing at first and signals when ready."""

    ready = Signal(str)

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._tasks = Tasks(self, threads=2)
        self._cache: OrderedDict[str, QPixmap] = OrderedDict()
        self._waiting: set[str] = set()
        self._library: Library | None = None

    def set_library(self, library: Library) -> None:
        self._library = library
        self._cache.clear()
        self._waiting.clear()

    def get(self, card: Card) -> QPixmap | None:
        picture = self._cache.get(card.id)
        if picture:
            self._cache.move_to_end(card.id)
            return picture
        if card.id not in self._waiting and self._library:
            self._waiting.add(card.id)
            library = self._library
            self._tasks.run(
                lambda: self._load(library, card),
                lambda image: self._loaded(library, card.id, image),
                lambda _error: None,  # stays an empty frame
            )
        return None

    def forget(self, card_id: str) -> None:
        self._cache.pop(card_id, None)
        self._waiting.discard(card_id)

    @staticmethod
    def _load(library: Library, card: Card) -> QImage:
        image = QImage(str(service.thumbnail(library, card)))
        return image.scaled(
            SMALL_PX,
            SMALL_PX,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _loaded(self, library: Library, card_id: str, image: QImage) -> None:
        if library is not self._library or card_id not in self._waiting:
            return
        self._waiting.discard(card_id)
        self._cache[card_id] = QPixmap.fromImage(image)
        while len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)
        self.ready.emit(card_id)

    def finish(self) -> None:
        self._tasks.finish()
