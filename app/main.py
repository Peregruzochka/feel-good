import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

from app.backend.runner import start_server


def main() -> None:
    # QtWebEngine requires shared OpenGL contexts before the QApplication exists.
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("Feel Good")

    server = start_server()

    window = QMainWindow()
    window.setWindowTitle("Feel Good")
    window.resize(1150, 780)
    window.setMinimumSize(900, 620)

    view = QWebEngineView()
    view.load(QUrl(f"http://127.0.0.1:{server.port}/"))
    window.setCentralWidget(view)
    qt_app.aboutToQuit.connect(server.stop)

    window.show()
    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
