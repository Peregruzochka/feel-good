"""System tray icon.

`app/assets/icon.png` is the single source of truth for the window and the tray
icon: replacing the file rebrands the app on the next launch, no code edits.
The tray keeps the app alive after the window closes; its menu is the only way
back in («Показать») and the only way out («Выход»).
"""

from pathlib import Path

from loguru import logger
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QMenu, QSystemTrayIcon

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
ICON_PATH = ASSETS_DIR / "icon.png"


def app_icon() -> QIcon:
    """The stub icon from the single PNG; replacing the file rebrands the app."""
    if not ICON_PATH.exists():
        logger.warning("icon file {} is missing: window and tray get a blank icon", ICON_PATH)
    return QIcon(str(ICON_PATH))


class TrayController:
    """Tray icon with «Показать» (bring the window back) and «Выход» (real exit)."""

    def __init__(self, window: QMainWindow):
        self._window = window
        self._tray = QSystemTrayIcon(app_icon())
        self._tray.setToolTip("Feel Good")
        self._shown = False

        # QMenu cannot parent to a QSystemTrayIcon (it is not a QWidget); the
        # controller holds the menu instead, for the app's lifetime like the tray.
        self._menu = QMenu()
        show_action = QAction("Показать", self._menu)
        show_action.triggered.connect(self._show_window)
        quit_action = QAction("Выход", self._menu)
        quit_action.triggered.connect(QApplication.quit)
        self._menu.addAction(show_action)
        self._menu.addAction(quit_action)
        self._tray.setContextMenu(self._menu)

    def start(self) -> None:
        if QSystemTrayIcon.isSystemTrayAvailable():
            self._tray.show()
            self._shown = True

    @property
    def can_hide_window(self) -> bool:
        """The window may hide only where the tray icon is there to bring it back.

        Both halves matter: an icon that was never shown, and a tray that has
        vanished since (Explorer restart), each leave the hidden app unreachable.
        """
        return self._shown and QSystemTrayIcon.isSystemTrayAvailable()

    def stop(self) -> None:
        self._tray.hide()

    def _show_window(self) -> None:
        if self._window.isMinimized():
            self._window.showNormal()
        else:
            self._window.show()
        self._window.raise_()
        self._window.activateWindow()
