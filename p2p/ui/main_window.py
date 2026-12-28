"""Application shell: sidebar, navigation, full-screen chrome, live updates."""

from __future__ import annotations

import ctypes
import sys
import time
from typing import Any

from PySide6.QtCore import QEvent, QObject, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import QIcon, QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.monitor import Monitor, StartupResult
from ..core.verification import VerificationWorker
from .icons import icon
from .pages.connections import ConnectionsPage
from .pages.history_page import HistoryPage
from .pages.open_ports import OpenPortsPage
from .pages.port_investigation import PortInvestigationPage
from .pages.process_explorer import ProcessExplorerPage
from .pages.settings_page import SettingsPage
from .theme import (
    APP_ICON,
    FAINT,
    INK,
    LOGO,
    MUTED,
    SURFACE,
    bold,
    regular,
    semibold,
)

NAV = [
    ("ports", "Open ports", "ports"),
    ("connections", "Network connections", "connections"),
    ("processes", "Process explorer", "process"),
    ("history", "History", "history"),
    ("settings", "Settings", "settings"),
]

TITLES = {
    "ports": "Open ports",
    "connections": "Network connections",
    "processes": "Process explorer",
    "history": "History",
    "settings": "Settings",
    "port": "Port investigation",
    "process_detail": "Process investigation",
}


def is_admin() -> bool:
    if sys.platform != "win32":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return True


class TopControls(QWidget):
    """Window controls revealed only while the pointer is at the top edge."""

    def __init__(self, window: "MainWindow") -> None:
        super().__init__(window.centralWidget())
        self.window_ref = window
        self.setFixedHeight(44)
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.effect.setOpacity(0.0)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 4, 10, 0)
        layout.setSpacing(2)
        layout.addStretch(1)
        for name, tooltip, slot in (
            ("minimize", "Minimize", window.showMinimized),
            ("restore", "Toggle full screen", window.toggle_fullscreen),
            ("close", "Close", window.close),
        ):
            button = QPushButton()
            button.setObjectName("windowControlClose" if name == "close" else "windowControl")
            button.setIcon(icon(name, INK, 16))
            button.setIconSize(QSize(16, 16))
            button.setFixedSize(34, 34)
            button.setToolTip(tooltip)
            button.clicked.connect(slot)
            layout.addWidget(button)
        self.setVisible(True)

    def reveal(self, visible: bool) -> None:
        target = 1.0 if visible else 0.0
        if abs(self.effect.opacity() - target) < 0.01:
            return
        animation = QPropertyAnimation(self.effect, b"opacity", self)
        animation.setStartValue(self.effect.opacity())
        animation.setEndValue(target)
        animation.setDuration(130)
        animation.start()

    def relocate(self) -> None:
        self.setGeometry(self.window_ref.centralWidget().width() - 132, 0, 132, self.height())
        self.raise_()


class MainWindow(QMainWindow):
    def __init__(self, startup: StartupResult) -> None:
        super().__init__()
        self.settings = startup.settings
        self.history = startup.history
        self.provider = startup.provider
        self.snapshot = startup.snapshot
        self.current_page = "ports"
        self.nav_stack: list[tuple[str, dict[str, Any]]] = []
        self._requested_verification: set[tuple] = set()
        self._verification_results: dict[tuple, dict] = {}
        self._dirty_pages: set[str] = set()
        self._last_refresh = startup.snapshot.timestamp

        self.setWindowTitle("port2process")
        self.setWindowIcon(QIcon(str(APP_ICON)))
        self.setMinimumSize(1024, 700)

        self.monitor = Monitor(self.history, self.provider, float(self.settings.get("refresh_interval", 2.0)), self)
        self.monitor.snapshot_ready.connect(self.on_snapshot)
        self.monitor.error.connect(self.on_monitor_error)
        self.verifier = VerificationWorker(self)
        self.verifier.result_ready.connect(self.on_verified)

        self._build_ui()
        self._wire_pages()

        self.showFullScreen()
        self.top_controls.relocate()
        self.monitor.start()
        self.verifier.start()
        self.on_snapshot(startup.snapshot)

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        central.setStyleSheet("#central { background: #FFFFFF; }")
        central.setMouseTracking(True)
        self.setCentralWidget(central)

        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = self._build_sidebar()
        root.addWidget(self.sidebar)

        content = QWidget()
        content.setMouseTracking(True)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.topbar = self._build_topbar()
        content_layout.addWidget(self.topbar)

        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack)
        root.addWidget(content)

        self.pages: dict[str, QWidget] = {
            "ports": OpenPortsPage(self),
            "connections": ConnectionsPage(self),
            "processes": ProcessExplorerPage(self),
            "history": HistoryPage(self),
            "settings": SettingsPage(self),
            "port": PortInvestigationPage(self),
            "process_detail": PortInvestigationPage(self, process_mode=True),
        }
        for key, page in self.pages.items():
            self.stack.addWidget(page)

        self.top_controls = TopControls(self)
        central.installEventFilter(self)
        self._update_chrome()

    def _build_sidebar(self) -> QWidget:
        side = QWidget()
        side.setFixedWidth(272)
        side.setStyleSheet(
            "QWidget#sidebar { background: #FFFFFF; border-right: 1px solid #F0F0F3; }"
        )
        side.setObjectName("sidebar")
        layout = QVBoxLayout(side)
        layout.setContentsMargins(20, 26, 16, 20)
        layout.setSpacing(0)

        header = QWidget()
        head_layout = QHBoxLayout(header)
        head_layout.setContentsMargins(0, 0, 0, 0)
        head_layout.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(
            QPixmap(str(LOGO)).scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
        )
        head_layout.addWidget(logo)
        words = QWidget()
        word_layout = QVBoxLayout(words)
        word_layout.setContentsMargins(0, 0, 0, 0)
        word_layout.setSpacing(1)
        name = QLabel("port2process")
        name.setFont(bold(15))
        tagline = QLabel("Open ports, clearly.")
        tagline.setFont(regular(10))
        tagline.setStyleSheet(f"color: {FAINT};")
        word_layout.addWidget(name)
        word_layout.addWidget(tagline)
        head_layout.addWidget(words)
        head_layout.addStretch(1)
        layout.addWidget(header)
        layout.addSpacing(38)

        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label, icon_name in NAV:
            button = QPushButton(f"  {label}")
            button.setObjectName("navButton")
            button.setFont(semibold(12))
            button.setIcon(icon(icon_name, INK, 19))
            button.setIconSize(QSize(19, 19))
            button.setStyleSheet(
                f"""
                QPushButton#navButton {{
                    background: transparent; color: {MUTED}; border: 0;
                    border-radius: 12px; padding: 11px 10px; text-align: left;
                }}
                QPushButton#navButton:hover {{ background: #F6F6F8; color: {INK}; }}
                QPushButton#navButton[active="true"] {{ background: #EEF0FF; color: {INK}; }}
                """
            )
            button.clicked.connect(lambda _=False, k=key: self.navigate(k))
            self.nav_buttons[key] = button
            layout.addWidget(button)
            layout.addSpacing(3)

        layout.addStretch(1)

        if not is_admin():
            notice = QPushButton("  Limited view — restart as admin")
            notice.setObjectName("ghost")
            notice.setFont(semibold(11))
            notice.setIcon(icon("info", MUTED, 16))
            notice.setStyleSheet(f"QPushButton#ghost {{ color: {MUTED}; text-align: left; background: #F6F6F8; }}")
            notice.clicked.connect(self.restart_as_admin)
            layout.addWidget(notice)
            layout.addSpacing(12)

        offline = QLabel("LOCAL · OFFLINE")
        offline.setFont(semibold(10))
        offline.setStyleSheet(f"color: {FAINT}; letter-spacing: 1px;")
        layout.addWidget(offline)
        return side

    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(70)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(34, 16, 34, 0)
        layout.setSpacing(12)

        self.back_button = QPushButton()
        self.back_button.setObjectName("ghost")
        self.back_button.setIcon(icon("back", INK, 18))
        self.back_button.setFixedSize(34, 34)
        self.back_button.setToolTip("Back")
        self.back_button.clicked.connect(self.go_back)
        layout.addWidget(self.back_button)

        self.breadcrumbs = QLabel("Open ports")
        self.breadcrumbs.setFont(semibold(12))
        self.breadcrumbs.setStyleSheet(f"color: {MUTED};")
        layout.addWidget(self.breadcrumbs)
        layout.addStretch(1)

        self.status_label = QLabel("Starting…")
        self.status_label.setFont(regular(11))
        self.status_label.setStyleSheet(f"color: {FAINT};")
        layout.addWidget(self.status_label)

        refresh = QPushButton(" Refresh")
        refresh.setObjectName("ghost")
        refresh.setIcon(icon("refresh", INK, 16))
        refresh.clicked.connect(self.refresh_now)
        layout.addWidget(refresh)
        return bar

    # ------------------------------------------------------------------- pages
    def _wire_pages(self) -> None:
        ports = self.pages["ports"]
        ports.open_port.connect(self.open_port)
        ports.open_process.connect(self.open_process)
        investigation = self.pages["port"]
        investigation.open_process.connect(self.open_process)
        investigation.open_port.connect(self.open_port)
        investigation.export_requested.connect(self.on_export_request)
        connections = self.pages["connections"]
        connections.open_process.connect(self.open_process)
        explorer = self.pages["processes"]
        explorer.open_process.connect(self.open_process)
        detail = self.pages["process_detail"]
        detail.open_process.connect(self.open_process)
        detail.open_port.connect(self.open_port)
        detail.export_requested.connect(self.on_export_request)

    def navigate(self, key: str, payload: dict[str, Any] | None = None, *, history: bool = True) -> None:
        if key not in self.pages:
            return
        if history and key != self.current_page:
            self.nav_stack.append((self.current_page, {}))
        self.current_page = key
        page = self.pages[key]
        if hasattr(page, "set_context") and payload:
            page.set_context(payload)
        if key in self._dirty_pages:
            if hasattr(page, "set_snapshot"):
                page.set_snapshot(self.snapshot)
            self._dirty_pages.discard(key)
        self.stack.setCurrentWidget(page)
        self._update_chrome()
        if hasattr(page, "on_shown"):
            page.on_shown()

    def go_back(self) -> None:
        if not self.nav_stack:
            self.navigate("ports", history=False)
            return
        previous, _ = self.nav_stack.pop()
        self.navigate(previous, history=False)

    def open_port(self, entry, snapshot=None) -> None:
        if snapshot is not None:
            self.snapshot = snapshot
        investigation = self.pages["port"]
        investigation.set_context({"entry": entry})
        self.navigate("port", {"entry": entry})

    def open_process(self, key: tuple[int, int], snapshot=None) -> None:
        if snapshot is not None:
            self.snapshot = snapshot
        detail = self.pages["process_detail"]
        detail.set_context({"process_key": tuple(key)})
        self.navigate("process_detail", {"process_key": tuple(key)})

    def _update_chrome(self) -> None:
        for key, button in self.nav_buttons.items():
            button.setProperty("active", "true" if key == self.current_page else "false")
            button.style().unpolish(button)
            button.style().polish(button)
        trail = TITLES.get(self.current_page, "port2process")
        if self.current_page in ("port", "process_detail"):
            root = "Open ports" if self.current_page == "port" else "Process explorer"
            trail = f"{root}   ›   {trail}"
        self.breadcrumbs.setText(trail)
        self.back_button.setEnabled(bool(self.nav_stack) or self.current_page != "ports")

    # ------------------------------------------------------------------- data
    @staticmethod
    def _apply_verification(snapshot, token: tuple, result: dict) -> None:
        pid, created, path = token
        for entry in snapshot.port_entries:
            if entry.pid == pid and entry.create_time_us == created and entry.process and entry.process.exe == path:
                entry.sha256 = result.get("sha256")
                entry.hash_status = result.get("hash_status", "Not available")
                entry.signature_result = result.get("signature_result", "Not available")
                entry.signature_status = result.get("signature_status", "Not available")

    def on_snapshot(self, snapshot) -> None:
        self.snapshot = snapshot
        self._last_refresh = snapshot.timestamp
        for token, result in self._verification_results.items():
            self._apply_verification(snapshot, token, result)
        # Only the visible page is updated on each refresh. Hidden pages are
        # marked dirty and catch up when the user navigates to them.
        for key, page in self.pages.items():
            if key == self.current_page:
                if hasattr(page, "set_snapshot"):
                    try:
                        page.set_snapshot(snapshot)
                    except Exception:  # one bad page must not stop monitoring
                        pass
            else:
                self._dirty_pages.add(key)
        for entry in snapshot.port_entries:
            if not entry.process or not entry.process.exe:
                continue
            token = (entry.pid, entry.create_time_us, entry.process.exe)
            if token in self._requested_verification:
                continue
            self._requested_verification.add(token)
            self.verifier.enqueue(entry.process.exe, token)
        stamp = time.strftime("%H:%M:%S", time.localtime(snapshot.timestamp))
        self.status_label.setText(f"Updated {stamp}")
        if snapshot.warnings:
            self.status_label.setToolTip("\n".join(snapshot.warnings))

    def on_verified(self, result: dict) -> None:
        token = result.get("token")
        if token:
            self._verification_results[token] = result
            self._apply_verification(self.snapshot, token, result)
        for page in self.pages.values():
            if hasattr(page, "on_verified"):
                page.on_verified(token, result)

    def on_export_request(self, payload: dict) -> None:
        """Exports are implemented in the export module (phase 6)."""
        from ..core.export import export_interactive

        destination = export_interactive(payload, self.settings, self.history)
        if destination:
            self.status_label.setText(f"Exported to {destination}")

    def on_monitor_error(self, message: str) -> None:
        self.status_label.setText(message)

    def refresh_now(self) -> None:
        self.monitor.request_refresh()

    def set_refresh_interval(self, seconds: float) -> None:
        self.monitor.set_interval(seconds)

    def restart_as_admin(self) -> None:
        if sys.platform != "win32":
            return
        params = " ".join(f'"{part}"' if " " in str(part) else str(part) for part in sys.argv)
        try:
            result = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
            if int(result) > 32:
                self.close()
            else:
                self.status_label.setText("Restart was cancelled or blocked by Windows")
        except (OSError, AttributeError, ValueError):
            self.status_label.setText("Restart was cancelled or blocked by Windows")

    # ------------------------------------------------------------ interaction
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: F821
        if obj is self.centralWidget() and event.type() == QEvent.Type.MouseMove:
            self.top_controls.reveal(bool(event.position().y() < 26))  # type: ignore[union-attr]
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_F11:
            self.toggle_fullscreen()
        elif event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.showNormal()
        else:
            super().keyPressEvent(event)

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()
        self.top_controls.relocate()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "top_controls"):
            self.top_controls.relocate()

    def shutdown(self) -> None:
        """Idempotent cleanup; aboutToQuit and closeEvent both call this."""
        if getattr(self, "_shutdown", False):
            return
        self._shutdown = True
        for closer in (self.monitor.stop, self.verifier.stop, self.history.close):
            try:
                closer()
            except Exception:
                pass

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)
