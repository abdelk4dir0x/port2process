"""Entry point: real-step splash screen, then the full-screen main window."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QPropertyAnimation, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from .core.monitor import StartupWorker
from .ui.splash import Splash
from .ui.theme import GLOBAL_STYLE, apply_palette
from .ui.main_window import MainWindow

STEP_PROGRESS = {
    "Opening history…": 0.28,
    "Reading ports…": 0.62,
    "Starting monitor…": 0.92,
}

INSTANCE_KEY = "port2process-single-instance"


class InstanceGuard(QObject):
    """One app instance; later launches simply activate the running window."""

    activated = Signal()

    def __init__(self, key: str) -> None:
        super().__init__()
        self.key = key
        self.server: QLocalServer | None = None
        probe = QLocalSocket()
        probe.connectToServer(key)
        if probe.waitForConnected(250):
            probe.write(b"show")
            probe.flush()
            probe.waitForBytesWritten(150)
            probe.disconnectFromServer()
            self.is_secondary = True
            return
        self.is_secondary = False
        QLocalServer.removeServer(key)  # clear a stale socket from a crash
        self.server = QLocalServer(self)
        self.server.listen(key)
        self.server.newConnection.connect(self._incoming)

    def _incoming(self) -> None:
        connection = self.server.nextPendingConnection() if self.server else None
        if connection is not None:
            connection.readAll()
            connection.disconnectFromServer()
        self.activated.emit()

    def shutdown(self) -> None:
        if self.server is not None:
            self.server.close()
            QLocalServer.removeServer(self.key)
            self.server = None


def _activate(window) -> None:
    if window is None:
        return
    if window.isMinimized():
        window.showNormal()
    window.raise_()
    window.activateWindow()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--offscreen" in argv:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        argv.remove("--offscreen")
    smoke = "--smoke" in argv
    if smoke:
        argv.remove("--smoke")

    app = QApplication(argv)
    apply_palette(app)
    app.setStyleSheet(GLOBAL_STYLE)

    guard = InstanceGuard(INSTANCE_KEY)
    if guard.is_secondary:
        QTimer.singleShot(180, app.quit)
        return app.exec()
    app.aboutToQuit.connect(guard.shutdown)

    splash = Splash()
    splash.show()
    splash.set_step("Opening history…", 0.06)

    worker = StartupWorker()
    window: MainWindow | None = None

    def on_ready(result) -> None:
        nonlocal window
        window = MainWindow(result)
        window.setWindowOpacity(0.0)
        window.showFullScreen()
        fade = QPropertyAnimation(window, b"windowOpacity", window)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setDuration(420)
        fade.start()
        splash_fade = QPropertyAnimation(splash, b"windowOpacity", splash)
        splash_fade.setStartValue(1.0)
        splash_fade.setEndValue(0.0)
        splash_fade.setDuration(360)
        splash_fade.finished.connect(splash.close)
        splash_fade.start()
        if smoke:
            QTimer.singleShot(4000, app.quit)

    def on_failed(message: str) -> None:
        splash.close()
        QMessageBox.critical(None, "port2process", f"Could not start:\n{message}")

    worker.step.connect(lambda text: splash.set_step(text, STEP_PROGRESS.get(text, 0.5)))
    worker.ready.connect(on_ready)
    worker.failed.connect(on_failed)
    app.aboutToQuit.connect(lambda: window.shutdown() if window is not None else None)
    guard.activated.connect(lambda: _activate(window))
    worker.start()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
