"""Refresh interval, export folder, and an honest About panel."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from p2p import APP_NAME, __version__

from ...core.availability import NOT_AVAILABLE
from ..icons import icon
from ..theme import APP_ICON, FAINT, INK, LOGO, MUTED, SURFACE, bold, regular, semibold


class SettingRow(QWidget):
    def __init__(self, title: str, description: str) -> None:
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 12, 0, 12)
        self.layout.setSpacing(3)
        heading = QLabel(title)
        heading.setFont(semibold(13))
        heading.setStyleSheet(f"color: {INK};")
        detail = QLabel(description)
        detail.setFont(regular(11))
        detail.setStyleSheet(f"color: {MUTED};")
        detail.setWordWrap(True)
        self.layout.addWidget(heading)
        self.layout.addWidget(detail)
        self.control_layout = QHBoxLayout()
        self.control_layout.setContentsMargins(0, 4, 0, 0)
        self.layout.addLayout(self.control_layout)


class SettingsPage(QWidget):
    def __init__(self, main_window) -> None:
        super().__init__()
        self.main_window = main_window
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 34)
        root.setSpacing(0)
        title = QLabel("Settings")
        title.setFont(bold(30))
        title.setStyleSheet(f"color: {INK};")
        root.addWidget(title)
        subtitle = QLabel("Local preferences. Nothing is sent anywhere.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {MUTED};")
        root.addSpacing(3)
        root.addWidget(subtitle)
        root.addSpacing(22)

        interval = SettingRow("Refresh interval", "How often port2process reads the OS socket table. Default: 2 seconds.")
        self.spin = QDoubleSpinBox()
        self.spin.setRange(0.5, 60.0)
        self.spin.setSingleStep(0.5)
        self.spin.setDecimals(1)
        self.spin.setSuffix(" s")
        self.spin.setFixedWidth(130)
        self.spin.setStyleSheet(
            f"QDoubleSpinBox {{ background: {SURFACE}; border: 0; border-radius: 12px; padding: 8px 12px; }}"
        )
        self.spin.setValue(float(self.main_window.settings.get("refresh_interval", 2.0)))
        self.spin.valueChanged.connect(self._interval_changed)
        interval.control_layout.addWidget(self.spin)
        root.addWidget(interval)

        exports = SettingRow("Export folder", "Where CSV, JSON and HTML reports are saved by default.")
        self.folder_label = QLabel(str(self.main_window.settings.get("export_folder", "") or Path.home() / "Documents"))
        self.folder_label.setFont(regular(11))
        self.folder_label.setStyleSheet(f"color: {INK};")
        choose = QPushButton("Choose folder")
        choose.setObjectName("ghost")
        choose.clicked.connect(self._choose_folder)
        exports.control_layout.addWidget(self.folder_label)
        exports.control_layout.addWidget(choose)
        root.addWidget(exports)

        root.addSpacing(28)
        about_title = QLabel("About")
        about_title.setFont(bold(20))
        root.addWidget(about_title)
        root.addSpacing(14)

        about = QHBoxLayout()
        about.setAlignment(Qt.AlignmentFlag.AlignTop)
        logo = QLabel()
        logo.setPixmap(QPixmap(str(LOGO)).scaled(76, 76,
                      Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        about.addWidget(logo)
        info = QVBoxLayout()
        info.setSpacing(3)
        name = QLabel(f"{APP_NAME} {__version__}")
        name.setFont(bold(15))
        info.addWidget(name)
        desc = QLabel(
            "An investigation and visibility tool. It reports what the operating system tells it: "
            "open ports, owning processes, connections, file metadata and observation times. "
            "It is not a scanner, detector or scoring tool, and it makes no judgments about files or processes."
        )
        desc.setFont(regular(11))
        desc.setStyleSheet(f"color: {MUTED};")
        desc.setWordWrap(True)
        info.addWidget(desc)
        self.paths = QLabel("")
        self.paths.setFont(regular(10))
        self.paths.setStyleSheet(f"color: {FAINT};")
        self.paths.setWordWrap(True)
        info.addWidget(self.paths)
        about.addLayout(info, 1)
        root.addLayout(about)
        root.addStretch(1)

    def on_shown(self) -> None:
        history_path = getattr(self.main_window.history, "path", NOT_AVAILABLE)
        settings_path = getattr(self.main_window.settings, "path", NOT_AVAILABLE)
        self.paths.setText(f"History: {history_path}\nSettings: {settings_path}\nFully offline · no services or persistence mechanisms")

    def _interval_changed(self, value: float) -> None:
        self.main_window.settings.set("refresh_interval", value)
        self.main_window.set_refresh_interval(value)

    def _choose_folder(self) -> None:
        current = self.main_window.settings.get("export_folder", "") or str(Path.home() / "Documents")
        folder = QFileDialog.getExistingDirectory(self, "Export folder", current)
        if folder:
            self.main_window.settings.set("export_folder", folder)
            self.folder_label.setText(folder)
