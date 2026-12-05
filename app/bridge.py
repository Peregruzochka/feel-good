from PySide6.QtCore import QObject, Slot
from PySide6.QtWidgets import QMainWindow


class WindowBridge(QObject):
    """Slots the page calls over QWebChannel to drive the real window."""

    def __init__(self, window: QMainWindow, parent=None):
        super().__init__(parent)
        self._window = window

    @Slot()
    def minimize(self) -> None:
        self._window.showMinimized()

    @Slot()
    def close(self) -> None:
        # The window's closeEvent decides: hide to the tray, or exit where no tray exists.
        self._window.close()

    @Slot()
    def drag(self) -> None:
        handle = self._window.windowHandle()
        if handle is not None:
            handle.startSystemMove()
