# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller build for the Feel Good desktop app.

Build:  .venv/Scripts/pyinstaller feel-good.spec --noconfirm
Result: dist/FeelGood.exe (onefile, windowed, no UPX).
"""
from pathlib import Path

from PySide6.QtGui import QImage

ROOT = Path(SPECPATH)
EXE_NAME = "FeelGood"

# The exe-file icon is derived from the single PNG source at build time:
# PyInstaller's non-.ico icon support needs Pillow, which the venv does not carry.
ICON = ROOT / "build" / "icon.ico"
ICON.parent.mkdir(exist_ok=True)
if not QImage(str(ROOT / "app" / "assets" / "icon.png")).save(str(ICON)):
    raise RuntimeError("could not derive icon.ico from app/assets/icon.png")

# Qt side-modules the widgets app never touches; each also drops its DLLs from
# the bundle. WebEngine itself (core + widgets + webchannel) is the real weight.
UNUSED = [
    "tkinter",
    "PyQt5", "PyQt6", "PySide2",
    "PySide6.Qt3DAnimation", "PySide6.Qt3DCore", "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput", "PySide6.Qt3DLogic", "PySide6.Qt3DRender",
    "PySide6.QtAxContainer", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtDesigner", "PySide6.QtGraphs", "PySide6.QtGraphsWidgets",
    "PySide6.QtHelp", "PySide6.QtHttpServer", "PySide6.QtLocation",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtNetworkAuth",
    "PySide6.QtNfc", "PySide6.QtOpcUa", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtQuick3D", "PySide6.QtQuickControls2", "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects", "PySide6.QtScxml", "PySide6.QtSensors",
    "PySide6.QtSerialPort", "PySide6.QtSpatialAudio", "PySide6.QtSql",
    "PySide6.QtStateMachine", "PySide6.QtSvgWidgets", "PySide6.QtTest",
    "PySide6.QtTextToSpeech", "PySide6.QtUiTools", "PySide6.QtVirtualKeyboard",
    "PySide6.QtWebSockets", "PySide6.QtXml",
]

a = Analysis(
    ["app/main.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        ("app/static", "app/static"),
        ("app/assets", "app/assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=UNUSED,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=EXE_NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(ICON),
)
