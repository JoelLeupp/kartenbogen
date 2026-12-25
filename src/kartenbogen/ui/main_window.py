"""The window: connects the sidebar, both screens and the inbox."""

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMainWindow, QStackedWidget, QWidget

from kartenbogen import service
from kartenbogen.core.models import PageStatus
from kartenbogen.storage.app_config import AppConfig, save_config
from kartenbogen.storage.inbox import SCAN_SUFFIXES, Inbox
from kartenbogen.storage.library import Library, LibraryError
from kartenbogen.ui import texts
from kartenbogen.ui.crop_page import CropPage
from kartenbogen.ui.dialogs import SettingsDialog
from kartenbogen.ui.sheet_page import SheetPage
from kartenbogen.ui.sidebar import CROP, SHEET, Sidebar
from kartenbogen.ui.widgets import Toast, ask, row, show_error
from kartenbogen.ui.workers import Tasks

INBOX_INTERVAL_MS = 2000


class MainWindow(QMainWindow):
    def __init__(self, library: Library, config: AppConfig) -> None:
        super().__init__()
        self.setWindowTitle(texts.APP_NAME)
        self.setMinimumSize(1080, 680)
        self.resize(1280, 800)
        self.setAcceptDrops(True)
        self.config = config
        self.library = library
        self.tasks = Tasks(self)
        self._import_tasks = Tasks(self)
        self._inbox_tasks = Tasks(self)

        self.sidebar = Sidebar()
        self.sheet_page = SheetPage(self.tasks)
        self.crop_page = CropPage(self.tasks)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.sheet_page)
        self.stack.addWidget(self.crop_page)
        content = QWidget()
        content.setLayout(row(self.sidebar, self.stack, spacing=0))
        self.setCentralWidget(content)
        self.toast = Toast(content)

        self._filter: str | None = None
        self.sidebar.screen_chosen.connect(self.show_screen)
        self.sidebar.label_chosen.connect(self._choose_label)
        self.sidebar.rename_label.connect(self._rename_label)
        self.sidebar.delete_label.connect(self._delete_label)
        self.sidebar.page_chosen.connect(self.crop_page.open_page)
        self.sidebar.save_certain.connect(self.crop_page.save_certain)
        self.sidebar.add_scans.connect(self._choose_scans)
        self.sidebar.open_settings.connect(self._open_settings)
        self.sheet_page.labels_changed.connect(self._show_labels)
        self.sheet_page.crop_requested.connect(self._crop_again)
        self.sheet_page.message.connect(self.toast.show_message)
        self.crop_page.pages_changed.connect(self._show_pages)
        self.crop_page.cards_saved.connect(self._cards_saved)
        self.crop_page.message.connect(self.toast.show_message)

        self._inbox_timer = QTimer(self)
        self._inbox_timer.setInterval(INBOX_INTERVAL_MS)
        self._inbox_timer.timeout.connect(self._poll_inbox)
        self._use_library(library)

    # Library ------------------------------------------------------------

    def _use_library(self, library: Library) -> None:
        self.library = library
        self._filter = None
        self.sheet_page.set_library(library)
        self.crop_page.set_library(library)
        custom = self.config.inbox_folder
        self.inbox = Inbox(Path(custom) if custom else library.inbox)
        self._polling = False
        self._inbox_timer.start()
        self._show_labels()
        self._show_pages()
        self.show_screen(SHEET)
        if library.unreadable:
            self.toast.show_message(texts.unreadable(len(library.unreadable)))

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self, self.library, self.inbox.folder)
        if dialog.exec() != SettingsDialog.DialogCode.Accepted:
            return
        data = self.library.data
        try:
            data.card_formats = dialog.formats
            data.crop_inset_mm = dialog.inset.value()
            self.library.save_data()
            folder = dialog.library_folder.folder()
            inbox = dialog.chosen_inbox()
            if inbox:
                Path(inbox).mkdir(parents=True, exist_ok=True)
            library = self.library
            if folder != self.library.root:
                self.crop_page.finish()
                library = Library.open(folder)
            self.config.library_folder = str(folder)
            self.config.inbox_folder = inbox
            save_config(self.config)
        except LibraryError:
            show_error(self, texts.LIBRARY_ERROR.format(folder=folder))
            return
        except OSError as error:
            show_error(self, texts.SAVE_ERROR.format(error=error))
            return
        if library is not self.library:
            self._use_library(library)
        else:
            self.inbox = Inbox(Path(inbox) if inbox else library.inbox)
            self.crop_page.set_formats()

    # Screens ------------------------------------------------------------

    def show_screen(self, screen: int) -> None:
        self.stack.setCurrentIndex(screen)
        self.sidebar.show_screen(screen)
        (self.sheet_page.grid if screen == SHEET else self.crop_page.canvas).setFocus()
        if screen == CROP and not self.crop_page.key:
            self.crop_page.open_next()

    def _show_labels(self) -> None:
        if self._filter and self._filter not in self.library.data.labels:
            self._filter = None
        self.sidebar.show_labels(self.library, self._filter)

    def _show_pages(self) -> None:
        page = self.crop_page
        self.sidebar.show_pages(
            self.library,
            page.pages(PageStatus.NEW),
            page.pages(PageStatus.DONE),
            page.key,
            len(page.certain_pages()),
        )

    def _choose_label(self, name: str | None) -> None:
        self._filter = name
        self.sheet_page.set_filter(name)

    def _rename_label(self, name: str) -> None:
        new, accepted = QInputDialog.getText(
            self, texts.RENAME_LABEL_TITLE, texts.NEW_LABEL_TITLE, text=name
        )
        if accepted and new.strip():
            self._change_labels(lambda: self.library.rename_label(name, new))

    def _delete_label(self, name: str) -> None:
        count = sum(name in card.labels for card in self.library.cards_sorted())
        if ask(self, texts.delete_label(name, count), texts.DELETE_CONFIRM):
            self._change_labels(lambda: self.library.delete_label(name))

    def _change_labels(self, action) -> None:
        try:
            action()
        except OSError as error:
            show_error(self, texts.SAVE_ERROR.format(error=error))
        self._show_labels()
        self.sheet_page.set_filter(self._filter)
        self.sheet_page.refresh()

    def _crop_again(self, card_id: str) -> None:
        if self.crop_page.open_card(card_id):
            self.show_screen(CROP)

    def _cards_saved(self, cards: list) -> None:
        for card in cards:
            self.sheet_page.pictures.forget(card.id)
        self.sheet_page.refresh()
        self._show_labels()
        self.toast.show_message(texts.cards_saved(len(cards)))
        if not self.crop_page.open_next():
            self.show_screen(SHEET)

    # Import -------------------------------------------------------------

    def _choose_scans(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, texts.ADD_SCANS, "", texts.SCAN_FILTER)
        self.import_files([Path(path) for path in paths])

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if self._dropped(event):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        event.acceptProposedAction()
        self.import_files(self._dropped(event))

    @staticmethod
    def _dropped(event) -> list[Path]:
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        return [path for path in paths if path.suffix.lower() in SCAN_SUFFIXES]

    def _poll_inbox(self) -> None:
        """Look for new scans, but not while the last look is still running."""
        if self._polling:
            return
        self._polling = True
        inbox = self.inbox

        def done(paths: list[Path]) -> None:
            self._polling = False
            if paths and inbox is self.inbox:
                self.import_files(paths, from_inbox=True)

        self._inbox_tasks.run(inbox.poll, done)

    def import_files(self, paths: list[Path], from_inbox: bool = False) -> None:
        if not paths:
            return
        library, tasks = self.library, self._import_tasks

        def work() -> tuple[int, int, list[str]]:
            pages, known, failed = 0, 0, []
            for i, path in enumerate(paths, 1):
                if tasks.closed:
                    break
                text = texts.importing(i, len(paths))
                if not from_inbox or not library.knows_file(path):
                    tasks.report(lambda text=text: self.sidebar.show_progress(text))
                try:
                    scan, new = service.import_scan(library, path)
                except Exception:
                    service.log.exception("Import of %s failed", path)
                    failed.append(path.name)
                    continue
                if new:
                    pages += len(scan.pages)
                    tasks.report(self._show_pages)
                else:
                    known += 1
            return pages, known, failed

        def done(result: tuple[int, int, list[str]]) -> None:
            self.sidebar.show_progress("")
            pages, known, failed = result
            if library is not self.library:
                return
            if from_inbox:
                known = 0  # files stay in the inbox, so this is normal
            message = texts.import_result(pages, known, failed)
            if message:
                self.toast.show_message(message)
            self._show_pages()
            if pages and (not from_inbox or self.stack.currentIndex() == CROP):
                self.show_screen(CROP)

        def failed(error: Exception) -> None:
            self.sidebar.show_progress("")
            show_error(self, texts.SAVE_ERROR.format(error=error))

        tasks.run(work, done, failed)

    # Window -------------------------------------------------------------

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.toast.place()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._inbox_timer.stop()
        self.crop_page.finish()
        self.sheet_page.finish()
        for tasks in (self._inbox_tasks, self._import_tasks, self.tasks):
            tasks.finish()
        super().closeEvent(event)
