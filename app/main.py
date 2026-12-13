import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from loguru import logger
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCloseEvent
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

from app.backend.logging_setup import setup_logging
from app.backend.runner import start_server
from app.bridge import WindowBridge
from app.tray import TrayController, app_icon

APP_USER_MODEL_ID = "feel-good.desktop"


def _claim_taskbar_identity() -> None:
    """Tell Windows this process is its own app, not another python.exe run.

    Without an explicit AppUserModelID the taskbar groups the button under the
    interpreter's identity and can show the python icon instead of the window's.
    """
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except OSError:
        logger.warning("could not set the AppUserModelID: the taskbar may show a default icon")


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


def _split_dev_arguments(argv: list[str]) -> tuple[list[str], int]:
    """Pull the dev flags (`--console`, `--port N`) out of argv: Qt and Chromium never see them.

    `--port` pins the backend port, so tools/device.py can reach it without the port file.
    """
    port = 0
    rest: list[str] = []
    skip_next = False
    for i, arg in enumerate(argv):
        if skip_next:
            skip_next = False
            continue
        if arg == "--console":
            continue
        if arg == "--port":
            port = int(argv[i + 1])
            skip_next = True
            continue
        rest.append(arg)
    return rest, port


def main() -> None:
    """Open the window; the console the process was launched from shows the backend log.

    `--console` is a documented alias of the same behaviour; both dev flags are dropped
    from argv so Qt and Chromium never see a foreign option.
    """
    # QtWebEngine requires shared OpenGL contexts before the QApplication exists.
    _claim_taskbar_identity()
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    qt_args, port = _split_dev_arguments(sys.argv)
    qt_app = QApplication(qt_args)
    qt_app.setApplicationName("Feel Good")
    icon = app_icon()
    qt_app.setWindowIcon(icon)

    server = start_server(port=port)

    window = MainWindow()
    window.setWindowTitle("Feel Good")
    # Flags and attributes first: the icon is applied to the window in its final state.
    window.setWindowFlags(Qt.WindowType.FramelessWindowHint)
    window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    window.setWindowIcon(icon)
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
