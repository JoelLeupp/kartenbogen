"""First start and settings."""

from pathlib import Path

from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHeaderView,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from kartenbogen.core.formats import CUSTOM_FOLDER
from kartenbogen.core.models import CardFormat
from kartenbogen.core.units import format_cm, parse_cm
from kartenbogen.storage.library import INBOX, Library
from kartenbogen.ui import texts
from kartenbogen.ui.widgets import ValueSlider, button, column, label, row, show_error


class FolderField(QWidget):
    def __init__(self, folder: Path) -> None:
        super().__init__()
        self.field = QLineEdit(str(folder))
        self.field.setMinimumWidth(330)
        choose = button(texts.CHOOSE_FOLDER)
        choose.clicked.connect(self._choose)
        self.setLayout(row(self.field, choose, spacing=8))

    def _choose(self) -> None:
        start = self.folder()
        while not start.exists() and start != start.parent:
            start = start.parent
        chosen = QFileDialog.getExistingDirectory(self, texts.CHOOSE_FOLDER, str(start))
        if chosen:
            self.field.setText(chosen)

    def folder(self) -> Path:
        return Path(self.field.text().strip()).expanduser()


def default_library_folder() -> Path:
    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(documents or Path.home()) / texts.DEFAULT_FOLDER


class WelcomeDialog(QDialog):
    def __init__(self, folder: Path, message: str = "") -> None:
        super().__init__()
        self.setWindowTitle(texts.APP_NAME)
        self.folder = FolderField(folder)
        start = button(texts.START, "main")
        start.setDefault(True)
        start.clicked.connect(self._accept)
        layout = column(18, (30, 28, 30, 28))
        layout.addWidget(label(texts.WELCOME_TITLE, "title"))
        text = label(message or texts.WELCOME, wrap=True)
        text.setMinimumWidth(480)
        layout.addWidget(text)
        layout.addWidget(self.folder)
        layout.addWidget(start)
        self.setLayout(layout)

    def _accept(self) -> None:
        if self.folder.field.text().strip() and self.folder.folder().is_absolute():
            self.accept()


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget, library: Library, inbox: Path) -> None:
        super().__init__(parent)
        self.setWindowTitle(texts.SETTINGS)
        self._library = library
        self.formats: list[CardFormat] = []
        self.library_folder = FolderField(library.root)
        self.inbox_folder = FolderField(inbox)
        self.inset = ValueSlider(texts.INSET, 0, 3, 0.1, texts.millimetres)
        self.inset.set_value(library.data.crop_inset_mm)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(texts.FORMAT_COLUMNS)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(200)
        self.setMinimumWidth(560)
        for item in library.data.card_formats:
            self._add_row(item.id, item.name, item.width_mm, item.height_mm)
        add, remove = button(texts.ADD_FORMAT), button(texts.REMOVE_FORMAT)
        add.clicked.connect(lambda: self._add_row("", texts.NEW_FORMAT, 100, 100))
        remove.clicked.connect(self._remove_row)

        save, cancel = button(texts.SAVE, "main"), button(texts.CANCEL)
        save.clicked.connect(self._accept)
        cancel.clicked.connect(self.reject)

        layout = column(8, (26, 24, 26, 24))
        for title, field, hint in (
            (texts.LIBRARY_FOLDER, self.library_folder, ""),
            (texts.INBOX_FOLDER, self.inbox_folder, texts.INBOX_HINT),
        ):
            layout.addWidget(label(title, "section"))
            layout.addWidget(field)
            if hint:
                layout.addWidget(label(hint, "hint", wrap=True))
            layout.addSpacing(10)
        layout.addWidget(label(texts.CARD_FORMATS, "section"))
        layout.addWidget(self.table, 1)
        layout.addLayout(row(add, remove, spacing=8))
        layout.addSpacing(10)
        layout.addWidget(self.inset)
        layout.addWidget(label(texts.INSET_HINT, "hint", wrap=True))
        layout.addSpacing(10)
        layout.addLayout(row(cancel, save, spacing=8))
        self.setLayout(layout)
        self.resize(560, layout.heightForWidth(560) + 60)

    def _add_row(self, format_id: str, name: str, width: float, height: float) -> None:
        index = self.table.rowCount()
        self.table.insertRow(index)
        first = QTableWidgetItem(name)
        first.setData(Qt.ItemDataRole.UserRole, format_id)
        self.table.setItem(index, 0, first)
        for column_index, value in ((1, width), (2, height)):
            self.table.setItem(index, column_index, QTableWidgetItem(format_cm(value)))
        self.table.selectRow(index)

    def _remove_row(self) -> None:
        if self.table.currentRow() >= 0 and self.table.rowCount() > 1:
            self.table.removeRow(self.table.currentRow())

    def _read_formats(self) -> list[CardFormat] | None:
        known = {item.id: item for item in self._library.data.card_formats}
        result = []
        for index in range(self.table.rowCount()):
            first = self.table.item(index, 0)
            name = first.text().strip()
            width, height = (parse_cm(self.table.item(index, i).text()) for i in (1, 2))
            if not name or not all(v and 10 <= v <= 1000 for v in (width, height)):
                return None
            old = known.get(first.data(Qt.ItemDataRole.UserRole))
            values = {
                "name": name,
                "width_mm": max(width, height),
                "height_mm": min(width, height),
                "folder": old.folder if old else CUSTOM_FOLDER,
            }
            if old:
                values["id"] = old.id
            result.append(CardFormat(**values))
        return result

    def _accept(self) -> None:
        formats = self._read_formats()
        if formats is None:
            show_error(self, texts.FORMAT_ERROR)
            return
        folders = (self.library_folder, self.inbox_folder)
        if all(f.field.text().strip() and f.folder().is_absolute() for f in folders):
            self.formats = formats
            self.accept()

    def chosen_inbox(self) -> str | None:
        """None means: the inbox inside the library folder."""
        folder = self.inbox_folder.folder()
        library = self.library_folder.folder()
        return None if folder in (library / INBOX, self._library.inbox) else str(folder)
