"""Draw the app icon in the formats of the three systems into build/icons."""

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image  # noqa: E402
from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QIcon  # noqa: E402

root = Path(__file__).resolve().parent.parent
target = root / "build" / "icons"
target.mkdir(parents=True, exist_ok=True)
app = QGuiApplication([])
source = root / "src" / "kartenbogen" / "ui" / "icons" / "app.svg"
QIcon(str(source)).pixmap(QSize(1024, 1024)).save(str(target / "app.png"))
with Image.open(target / "app.png") as picture:
    picture = picture.convert("RGBA").resize((1024, 1024), Image.Resampling.LANCZOS)
    picture.save(target / "app.ico", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
    picture.save(target / "app.icns")
    picture.resize((256, 256), Image.Resampling.LANCZOS).save(target / "kartenbogen.png")
