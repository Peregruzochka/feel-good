"""Data files of the app (frontend, icon) in dev and packaged runs.

The onefile build unpacks its data next to a temporary `_MEIPASS` root, where
`__file__`-based paths do not point; packaged runs resolve against it instead,
dev runs against this package. Both keep the same `app/...` layout inside.
"""

import sys
from pathlib import Path


def data_root() -> Path:
    if getattr(sys, "frozen", False):
        # The onefile bootloader always provides _MEIPASS next to the unpacked data.
        return Path(sys._MEIPASS) / "app"
    return Path(__file__).resolve().parent


def static_dir() -> Path:
    """The served frontend (index.html, qwebchannel.js)."""
    return data_root() / "static"


def icon_path() -> Path:
    """The single PNG that rebrands the window, the tray and the taskbar."""
    return data_root() / "assets" / "icon.png"
