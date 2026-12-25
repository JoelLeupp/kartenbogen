"""Navigation, labels and new scans."""

from functools import partial

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QMenu, QStackedWidget, QVBoxLayout, QWidget

from kartenbogen import service
from kartenbogen.core.models import Scan, ScanPage
from kartenbogen.storage.library import Library
from kartenbogen.ui import texts, theme
from kartenbogen.ui.crop_page import PageKey
from kartenbogen.ui.sheet_page import WITHOUT_LABEL
from kartenbogen.ui.widgets import (
    ScanItem,
    SideItem,
    button,
    clear_layout,
    column,
    label,
    scroll_area,
)

SHEET, CROP = 0, 1


class Sidebar(QFrame):
    screen_chosen = Signal(int)
    label_chosen = Signal(object)  # None: all, "": without label
    rename_label = Signal(str)
    delete_label = Signal(str)
    page_chosen = Signal(object)
    save_certain = Signal()
    add_scans = Signal()
    open_settings = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sidebar")
        self.setFixedWidth(theme.SIDEBAR_WIDTH)
        self._pictures: dict[str, QPixmap] = {}

        self.nav = [button(texts.NAV_SHEET, checkable=True), button(texts.NAV_CROP, checkable=True)]
        for i, item in enumerate(self.nav):
            item.setAutoExclusive(True)
            item.clicked.connect(lambda _=False, screen=i: self.screen_chosen.emit(screen))

        self._labels = self._list()
        self._scans = self._list()
        self.stack = QStackedWidget()
        for layout in (self._labels, self._scans):
            holder = QWidget()
            holder.setLayout(layout)
            self.stack.addWidget(scroll_area(holder))

        self.certain = button("", "outline")
        self.certain.setStyleSheet("font-size: 14px; padding: 0 4px;")
        self.certain.setToolTip(texts.SAVE_CERTAIN_TIP)
        self.certain.clicked.connect(self.save_certain)
        self.certain.hide()
        self.progress = label(name="progress", wrap=True)
        self.progress.hide()
        self.add = button(texts.ADD_SCANS, "outline")
        self.add.clicked.connect(self.add_scans)
        self.settings = button(texts.SETTINGS, "quiet")
        self.settings.clicked.connect(self.open_settings)

        layout = column(4, (14, 24, 14, 12))
        layout.addWidget(label(texts.APP_NAME, "appName"))
        layout.addSpacing(18)
        for item in self.nav:
            layout.addWidget(item)
        layout.addSpacing(10)
        layout.addWidget(self.stack, 1)
        layout.addSpacing(6)
        layout.addWidget(self.progress)
        layout.addWidget(self.certain)
        layout.addSpacing(4)
        layout.addWidget(self.add)
        layout.addWidget(self.settings)
        self.setLayout(layout)

    @staticmethod
    def _list() -> QVBoxLayout:
        layout = column(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        return layout

    def show_screen(self, screen: int) -> None:
        self.nav[screen].setChecked(True)
        self.stack.setCurrentIndex(screen)
        self._show_certain()

    # Labels -------------------------------------------------------------

    def show_labels(self, library: Library, chosen: str | None) -> None:
        clear_layout(self._labels)
        cards = library.cards_sorted()
        self._labels.addWidget(self._heading(texts.LABELS))
        entries = [(None, texts.ALL, len(cards))]
        for name in library.data.labels:
            entries.append((name, name, sum(name in card.labels for card in cards)))
        without = sum(not card.labels for card in cards)
        if without:
            entries.append((WITHOUT_LABEL, texts.WITHOUT_LABEL, without))
        for value, name, count in entries:
            item = SideItem(name, count)
            item.setChecked(value == chosen)
            item.clicked.connect(partial(self._choose_label, value))
            if value:
                item.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                item.customContextMenuRequested.connect(partial(self._label_menu, item, value))
            self._labels.addWidget(item)

    def _choose_label(self, value: str | None, _checked: bool = False) -> None:
        self.label_chosen.emit(value)

    @staticmethod
    def _heading(text: str) -> QWidget:
        result = label(text, "sectionOnDark")
        result.setFixedHeight(36)
        return result

    def _label_menu(self, item: SideItem, name: str, point: QPoint) -> None:
        menu = QMenu(self.window())
        menu.addAction(texts.RENAME, lambda: self.rename_label.emit(name))
        menu.addAction(texts.DELETE_LABEL, lambda: self.delete_label.emit(name))
        menu.exec(item.mapToGlobal(point))
        menu.deleteLater()

    # Scans --------------------------------------------------------------

    def show_pages(
        self,
        library: Library,
        new: list[tuple[Scan, ScanPage]],
        done: list[tuple[Scan, ScanPage]],
        chosen: PageKey | None,
        certain: int,
    ) -> None:
        clear_layout(self._scans)
        for title, pages in ((texts.NEW_SCANS, new), (texts.DONE_SCANS, done)):
            if not pages:
                continue
            self._scans.addWidget(self._heading(title))
            for scan, page in pages:
                key = PageKey(scan.id, page.index)
                item = ScanItem(
                    self._picture(library, scan, page),
                    scan.name,
                    texts.page_name(page),
                    texts.page_status(page),
                )
                item.setChecked(key == chosen)
                item.clicked.connect(partial(self._choose_page, key))
                self._scans.addWidget(item)
        self._certain_count = certain
        self._show_certain()

    _certain_count = 0

    def _show_certain(self) -> None:
        self.certain.setText(texts.save_certain(self._certain_count))
        self.certain.setVisible(self._certain_count > 1 and self.stack.currentIndex() == CROP)

    def _choose_page(self, key: PageKey, _checked: bool = False) -> None:
        self.page_chosen.emit(key)

    def _picture(self, library: Library, scan: Scan, page: ScanPage) -> QPixmap:
        path = str(service.page_picture(library, scan, page))
        if path not in self._pictures:
            self._pictures[path] = QPixmap(path)
        return self._pictures[path]

    def show_progress(self, text: str) -> None:
        self.progress.setText(text)
        self.progress.setVisible(bool(text))
