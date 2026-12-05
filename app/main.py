import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

from app.backend.logging_setup import setup_logging
from app.backend.runner import start_server
from app.bridge import WindowBridge
from app.tray import TrayController, app_icon


class MainWindow(QMainWindow):
    """Frameless shell whose close is a hide: the session lives on in the tray."""

    def __init__(self):
        super().__init__()
        self.tray: TrayController | None = None  # wired in main(), before the first close
        self._session_ending = False

    def closeEvent(self, event: QCloseEvent) -> None:
        # A random click hides to the tray; without a tray (rare on Windows), or at
        # the session's end (logoff, shutdown), closing is real.
        if self.tray is not None and self.tray.can_hide_window and not self._session_ending:
            event.ignore()
            self.hide()
            return
        event.accept()  # closing the last window quits the app (the Qt default)

    def mark_session_end(self) -> None:
        self._session_ending = True


def main() -> None:
    """Open the window; the console the process was launched from shows the backend log.

    `--console` is a documented alias of the same behaviour; it is dropped from argv
    so Qt and Chromium never see a foreign option.
    """
    # QtWebEngine requires shared OpenGL contexts before the QApplication exists.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    qt_app = QApplication([arg for arg in sys.argv if arg != "--console"])
    qt_app.setApplicationName("Feel Good")
    icon = app_icon()
    qt_app.setWindowIcon(icon)

    server = start_server()

    window = MainWindow()
    window.setWindowTitle("Feel Good")
    window.setWindowIcon(icon)
    window.setWindowFlags(Qt.WindowType.FramelessWindowHint)
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    window.resize(1150, 780)
    window.setMinimumSize(900, 620)

    view = QWebEngineView()
    # The page paints the rounded window on a transparent shell; the desktop shows through.
    view.page().setBackgroundColor(Qt.GlobalColor.transparent)

    # The channel must exist before the load starts, or the page never gets qt.webChannelTransport.
    channel = QWebChannel(view.page())
    bridge = WindowBridge(window)  # held for the app's lifetime: QWebChannel only wraps it
    channel.registerObject("bridge", bridge)
    view.page().setWebChannel(channel)

    view.load(QUrl(server.base_url))
    window.setCentralWidget(view)

    tray = TrayController(window)  # held for the app's lifetime, like the bridge
    window.tray = tray

    # Logoff and shutdown deliver a close the window must not hide from.
    qt_app.commitDataRequest.connect(window.mark_session_end)

    qt_app.aboutToQuit.connect(server.stop)
    qt_app.aboutToQuit.connect(tray.stop)

    window.show()
    tray.start()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    setup_logging()
    main()
