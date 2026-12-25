# PyInstaller recipe. Run from the repository root:
#   uv run --group package python packaging/make_icons.py
#   uv run --group package pyinstaller --noconfirm packaging/kartenbogen.spec
import sys
from pathlib import Path

root = Path(SPECPATH).parent
package = root / "src" / "kartenbogen"
sys.path.insert(0, str(root / "src"))
from kartenbogen import __version__  # noqa: E402

icons = root / "build" / "icons"
icon = {"win32": icons / "app.ico", "darwin": icons / "app.icns"}.get(sys.platform)

analysis = Analysis(
    [str(root / "packaging" / "start.py")],
    pathex=[str(root / "src")],
    datas=[
        (str(package / "ui" / "fonts"), "kartenbogen/ui/fonts"),
        (str(package / "ui" / "icons"), "kartenbogen/ui/icons"),
        (str(root / "LICENSE"), "."),
    ],
    # Loaded by Qt itself, so PyInstaller cannot see that it is needed.
    hiddenimports=["PySide6.QtSvg"],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick"],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="Kartenbogen" if sys.platform != "linux" else "kartenbogen",
    console=False,
    icon=str(icon) if icon else None,
)
files = COLLECT(exe, analysis.binaries, analysis.datas, name="kartenbogen")
if sys.platform == "darwin":
    app = BUNDLE(
        files,
        name="Kartenbogen.app",
        icon=str(icon),
        bundle_identifier="ch.kartenbogen.app",
        version=__version__,
        info_plist={"NSHighResolutionCapable": True, "CFBundleDevelopmentRegion": "de"},
    )
