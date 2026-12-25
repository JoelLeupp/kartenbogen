"""Look of the app: colors, font and style sheet. The only place for both."""

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon
from PySide6.QtWidgets import QApplication

PRIMARY = "#24472F"
PRIMARY_LIGHT = "#3A6246"
ACCENT = "#F2C14E"
SELECTION = "#C85F12"
TEXT = "#1F2E23"
TEXT_ON_DARK = "#FFFFFF"
TEXT_ON_DARK_MUTED = "#C6D8C4"
BACKGROUND = "#EEF3E6"
BACKGROUND_SHEET = "#DCE7CF"
SURFACE = "#FFFFFF"
CHIP = "#E4ECD9"
BORDER = "#C9D6BE"
BORDER_ON_DARK = "#9DB79F"
TRACK = "#D3DDC9"
SCAN_DIM = QColor(31, 46, 35, 140)

FAMILY = "Figtree"
FONT_FOLDER = Path(__file__).parent / "fonts"
ICON_FOLDER = Path(__file__).parent / "icons"

SIDEBAR_WIDTH = 206
CARDS_WIDTH = 398
SHEET_PANEL_WIDTH = 236
CROP_PANEL_WIDTH = 290


def font(size: int, weight: int = 400) -> QFont:
    result = QFont(FAMILY)
    result.setPixelSize(size)
    result.setWeight(QFont.Weight(weight))
    return result


def icon(name: str) -> QIcon:
    return QIcon(str(ICON_FOLDER / f"{name}.svg"))


def shadow(opacity: float) -> QColor:
    color = QColor(TEXT)
    color.setAlphaF(opacity)
    return color


STYLE = f"""
* {{ font-family: "{FAMILY}"; font-size: 15px; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox {{ background: {BACKGROUND}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 4px; }}

#sidebar, #sidebar QWidget {{ background: {PRIMARY}; color: {TEXT_ON_DARK}; }}
#appName {{ font-size: 23px; font-weight: 800; padding: 0 10px; }}
#sidebar #sectionOnDark {{ color: {TEXT_ON_DARK_MUTED}; font-weight: 700; padding: 0 14px; }}
#sidebar #progress {{ color: {TEXT_ON_DARK_MUTED}; font-size: 14px; padding: 0 10px; }}

#cardArea, #cropArea {{ background: {BACKGROUND}; }}
#sheetArea {{ background: {BACKGROUND_SHEET}; }}
#panel {{ background: {SURFACE}; }}
#labelBox {{ background: {SURFACE}; border-radius: 16px; }}
#previewBox {{ background: {BACKGROUND}; border-radius: 14px; }}
#title {{ font-size: 20px; font-weight: 800; }}
#section {{ font-weight: 800; }}
#sheetInfo {{ font-size: 16px; font-weight: 700; }}
#hint {{ font-size: 14px; }}
#empty {{ font-size: 16px; }}
#value {{ font-weight: 600; }}
#warning {{ background: #FCEBD9; border-radius: 10px; padding: 8px 10px; font-size: 14px; }}
#toast {{ background: {TEXT}; color: {TEXT_ON_DARK}; border-radius: 12px; padding: 12px 18px;
  font-weight: 600; }}

QPushButton {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
  min-height: 42px; padding: 0 14px; font-weight: 700; }}
QPushButton:hover {{ background: {BACKGROUND}; }}
QPushButton:checked {{ background: {PRIMARY}; color: {TEXT_ON_DARK}; border-color: {PRIMARY}; }}
QPushButton:disabled {{ color: #7C8A7E; background: {BACKGROUND}; }}
QPushButton:focus {{ border: 3px solid {SELECTION}; }}
QPushButton[kind="main"] {{ background: {ACCENT}; border-color: {ACCENT}; min-height: 48px;
  font-size: 16px; }}
QPushButton[kind="main"]:hover {{ background: #EDB535; }}
QPushButton[kind="main"]:disabled {{ background: #F5E4B8; border-color: #F5E4B8; }}
QPushButton[kind="main"]:focus {{ border-color: {SELECTION}; }}
QPushButton[kind="tight"] {{ padding: 0 4px; }}
QPushButton[kind="step"] {{ min-height: 26px; max-height: 26px; min-width: 26px;
  max-width: 26px; padding: 0; border-radius: 8px; }}
QPushButton[kind="chip"] {{ background: {CHIP}; border-color: {CHIP}; border-radius: 10px;
  min-height: 30px; padding: 0 11px; font-weight: 600; }}
QPushButton[kind="chip"]:hover {{ background: {TRACK}; }}
QPushButton[kind="chip"]:checked {{ background: {PRIMARY}; border-color: {PRIMARY}; }}
QPushButton[kind="chip"]:focus {{ border-color: {SELECTION}; }}

#sidebar QPushButton {{ background: transparent; border: 1px solid transparent;
  text-align: left; color: {TEXT_ON_DARK}; }}
#sidebar QPushButton:hover {{ background: {PRIMARY_LIGHT}; }}
#sidebar QPushButton:checked {{ background: {ACCENT}; color: {TEXT}; }}
#sidebar QPushButton:focus {{ border: 3px solid {ACCENT}; }}
#sidebar QPushButton[kind="outline"] {{ border: 1px solid {BORDER_ON_DARK}; text-align: center; }}
#sidebar QPushButton[kind="outline"]:focus {{ border: 3px solid {ACCENT}; }}
#sidebar QPushButton[kind="quiet"] {{ font-weight: 600; min-height: 32px; text-align: center;
  color: {TEXT_ON_DARK_MUTED}; }}

QLineEdit, QSpinBox, QDoubleSpinBox {{ background: {SURFACE}; border: 1px solid {BORDER};
  border-radius: 12px; min-height: 40px; padding: 0 10px; font-weight: 600;
  selection-background-color: {PRIMARY}; selection-color: {TEXT_ON_DARK}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{ border: 3px solid {SELECTION};
  padding: 0 8px; }}
QLineEdit[invalid="true"] {{ border: 2px solid #B3261E; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button,
QDoubleSpinBox::down-button {{ width: 0; border: none; }}

QCheckBox {{ spacing: 9px; border: 3px solid transparent; border-radius: 8px; }}
QCheckBox:focus {{ border-color: {SELECTION}; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 6px;
  border: 1px solid {BORDER}; background: {SURFACE}; }}
QCheckBox::indicator:checked {{ background: {PRIMARY}; border-color: {PRIMARY};
  image: url({{icons}}/check.svg); }}

QSlider {{ min-height: 24px; }}
QSlider::groove:horizontal {{ height: 4px; border-radius: 2px; background: {TRACK}; }}
QSlider::sub-page:horizontal {{ background: {PRIMARY}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -7px 0; border-radius: 9px;
  background: {PRIMARY}; }}
QSlider::handle:horizontal:focus {{ background: {SELECTION}; }}

QMenu {{ background: {SURFACE}; border: 1px solid {BORDER}; padding: 6px; }}
QMenu::item {{ padding: 8px 18px; border-radius: 8px; }}
QMenu::item:selected {{ background: {CHIP}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 8px; }}

QTableWidget {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px;
  gridline-color: {CHIP}; selection-background-color: {CHIP}; selection-color: {TEXT}; }}
QTableWidget QLineEdit {{ border-radius: 0; min-height: 0; padding: 0 4px; border: none; }}
QHeaderView::section {{ background: {SURFACE}; border: none; padding: 8px; font-weight: 700; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 3px; min-height: 40px; }}
#sidebar QScrollBar::handle:vertical {{ background: {PRIMARY_LIGHT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""


def apply(app: QApplication) -> None:
    for path in sorted(FONT_FOLDER.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
    app.setStyle("Fusion")
    app.setFont(font(15))
    app.setStyleSheet(STYLE.replace("{icons}", ICON_FOLDER.as_posix()))
