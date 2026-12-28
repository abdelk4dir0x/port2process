"""Browse stored observations and events from monitoring sessions."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from ...core.availability import NOT_AVAILABLE, format_timestamp
from ..theme import FAINT, INK, MUTED, bold, regular, semibold
from ..widgets import PillGroup, SearchField
from ..widgets_table import FactsTable

KINDS = [
    ("port", "Ports"),
    ("connection", "Connections"),
    ("process", "Processes"),
    ("event", "Events"),
]

COLUMNS = {
    "port": (["Protocol", "Local IP", "Port", "PID", "First seen", "Last seen"], [90, 170, 90, 90, 180, 180]),
    "connection": (["Protocol", "Local", "Remote", "State", "PID", "First seen", "Last seen"],
                   [80, 200, 220, 130, 80, 180, 180]),
    "process": (["PID", "Created", "Name", "Path", "User", "First seen", "Last seen"],
                [80, 190, 180, 330, 200, 180, 180]),
    "event": (["Time", "Kind", "Subject", "Detail"], [180, 130, 300, 520]),
}


class HistoryPage(QWidget):
    def __init__(self, main_window) -> None:
        super().__init__()
        self.main_window = main_window
        self.kind = "port"
        self.search_text = ""
        self._build()
        self._refresh_columns()
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 0)
        root.setSpacing(0)
        title = QLabel("History")
        title.setFont(bold(30))
        title.setStyleSheet(f"color: {INK};")
        root.addWidget(title)
        subtitle = QLabel("Observations recorded while port2process was monitoring, and nothing from before or after.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {MUTED};")
        root.addSpacing(3)
        root.addWidget(subtitle)
        root.addSpacing(20)

        controls = QHBoxLayout()
        controls.setSpacing(14)
        self.search = SearchField("Search history…", 340)
        self.search.textChanged.connect(self._on_search)
        controls.addWidget(self.search)
        self.pills = PillGroup(KINDS, self.kind)
        self.pills.changed.connect(self._set_kind)
        controls.addWidget(self.pills)
        controls.addStretch(1)
        clear = QPushButton("Clear history")
        clear.setObjectName("ghost")
        clear.clicked.connect(self._clear)
        controls.addWidget(clear)
        root.addLayout(controls)
        root.addSpacing(12)

        self.count = QLabel("")
        self.count.setFont(semibold(11))
        self.count.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.count)
        root.addSpacing(4)

        self.table = FactsTable(["", ""], [])
        root.addWidget(self.table)

        note = QLabel("First seen / last seen describe observation windows only. Very short-lived connections between refreshes are not recorded.")
        note.setFont(regular(10))
        note.setStyleSheet(f"color: {FAINT};")
        note.setWordWrap(True)
        root.addSpacing(10)
        root.addWidget(note)

    def _on_search(self, _text: str) -> None:
        self.search_text = self.search.text.lower()
        self.refresh()

    def _set_kind(self, key: str) -> None:
        self.kind = key
        self._refresh_columns()
        self.refresh()

    def _refresh_columns(self) -> None:
        columns, widths = COLUMNS[self.kind]
        self.table.setColumnCount(len(columns))
        self.table.setHorizontalHeaderLabels(columns)
        for index, width in enumerate(widths):
            self.table.setColumnWidth(index, width)

    def on_shown(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        rows = self.main_window.history.query(self.kind, search=self.search_text, limit=500)
        self.table.clear_rows()
        for row in rows:
            if self.kind == "port":
                values = [
                    row.get("protocol", NOT_AVAILABLE), row.get("local_ip", NOT_AVAILABLE),
                    row.get("local_port", NOT_AVAILABLE),
                    row.get("pid") if row.get("pid") is not None else NOT_AVAILABLE,
                    format_timestamp(row.get("first_seen")), format_timestamp(row.get("last_seen")),
                ]
            elif self.kind == "connection":
                rip = row.get("remote_ip") or NOT_AVAILABLE
                rport = row.get("remote_port")
                remote = f"{rip}:{rport}" if rport not in (None, -1) else NOT_AVAILABLE
                values = [
                    row.get("protocol", NOT_AVAILABLE),
                    f"{row.get('local_ip')}:{row.get('local_port')}", remote,
                    row.get("state", NOT_AVAILABLE),
                    row.get("pid") if row.get("pid") is not None else NOT_AVAILABLE,
                    format_timestamp(row.get("first_seen")), format_timestamp(row.get("last_seen")),
                ]
            elif self.kind == "process":
                created = row.get("create_time_us")
                values = [
                    row.get("pid", NOT_AVAILABLE),
                    format_timestamp(created / 1_000_000) if created and created > 0 else NOT_AVAILABLE,
                    row.get("name", NOT_AVAILABLE), row.get("exe") or NOT_AVAILABLE,
                    row.get("username") or NOT_AVAILABLE,
                    format_timestamp(row.get("first_seen")), format_timestamp(row.get("last_seen")),
                ]
            else:
                values = [
                    format_timestamp(row.get("ts")), row.get("kind", NOT_AVAILABLE),
                    row.get("subject", NOT_AVAILABLE), row.get("detail", NOT_AVAILABLE),
                ]
            self.table.add_row([str(v) for v in values])
        self.count.setText(f"{len(rows)} recorded observation{'s' if len(rows) != 1 else ''}")

    def _clear(self) -> None:
        answer = QMessageBox.question(
            self, "Clear history",
            "Remove all stored observations? This cannot be undone. Current monitoring continues.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.main_window.history.clear()
            self.refresh()
