"""Start the app."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import platformdirs
from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtWidgets import QApplication

from kartenbogen import __version__, selftest
from kartenbogen.storage.app_config import AppConfig, load_config, save_config
from kartenbogen.storage.library import Library, LibraryError
from kartenbogen.ui import texts, theme
from kartenbogen.ui.dialogs import WelcomeDialog, default_library_folder
from kartenbogen.ui.main_window import MainWindow


def _start_log() -> None:
    folder = Path(platformdirs.user_log_dir("kartenbogen", appauthor=False))
    try:
        folder.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(
            folder / "kartenbogen.log", maxBytes=500_000, backupCount=1, encoding="utf-8"
        )
    except OSError:
        handler = logging.StreamHandler()
    logging.basicConfig(
        level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(message)s"
    )


def create_app(arguments: list[str]) -> QApplication:
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Switzerland))
    app = QApplication(arguments)
    app.setApplicationName(texts.APP_NAME)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("kartenbogen")
    app.setWindowIcon(theme.icon("app"))
    # German texts for the dialogs that come with Qt.
    translator = QTranslator(app)
    folder = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load("qtbase_de", folder):
        app.installTranslator(translator)
    theme.apply(app)
    return app


def _open_library(config: AppConfig) -> Library | None:
    """Open the last folder, or ask for one."""
    message = ""
    folder = Path(config.library_folder) if config.library_folder else None
    # A folder that disappeared is probably on a drive that is not connected.
    ask = folder is None or not folder.is_dir()
    if folder and ask:
        message = texts.LIBRARY_ERROR.format(folder=folder)
    while True:
        if ask:
            dialog = WelcomeDialog(folder or default_library_folder(), message)
            if dialog.exec() != WelcomeDialog.DialogCode.Accepted:
                return None
            folder = dialog.folder.folder()
        try:
            library = Library.open(folder)
            if ask:
                config.library_folder = str(folder)
                save_config(config)
            return library
        except (OSError, LibraryError) as error:
            logging.error("Cannot open %s: %s", folder, error)
            message, ask = texts.LIBRARY_ERROR.format(folder=folder), True


def main() -> int:
    if "--version" in sys.argv:
        print(__version__)
        return 0
    app = create_app(sys.argv)
    if "--self-test" in sys.argv:
        selftest.run()
        return 0
    _start_log()
    config = load_config()
    library = _open_library(config)
    if library is None:
        return 0
    window = MainWindow(library, config)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
