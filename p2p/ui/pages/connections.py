"""Live network connections: process, PID, addresses, state, first/last seen."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ...core.availability import format_timestamp
from ...core.models import Snapshot
from ..theme import INK, MUTED, bold, regular, semibold
from ..widgets import PillGroup, SearchField
from ..widgets_table import FactsTable


class ConnectionsPage(QWidget):
    open_process = Signal(object)

    def __init__(self, main_window) -> None:
        super().__init__()
        self.main_window = main_window
        self.snapshot: Snapshot | None = None
        self.protocol = "all"
        self.state = "all"
        self.search_text = ""
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 0)
        root.setSpacing(0)
        title = QLabel("Network connections")
        title.setFont(bold(30))
        title.setStyleSheet(f"color: {INK};")
        root.addWidget(title)
        subtitle = QLabel("Every socket the OS reported. Click a row to investigate its process.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {MUTED};")
        root.addSpacing(3)
        root.addWidget(subtitle)
        root.addSpacing(20)

        controls = QHBoxLayout()
        controls.setSpacing(14)
        self.search = SearchField("Process, PID, remote address or port…", 400)
        self.search.textChanged.connect(self._on_search)
        controls.addWidget(self.search)
        self.protocol_pills = PillGroup([("all", "All"), ("TCP", "TCP"), ("UDP", "UDP")], "all")
        self.protocol_pills.changed.connect(self._set_protocol)
        controls.addWidget(self.protocol_pills)
        self.state_pills = PillGroup(
            [("all", "All states"), ("listening", "Listening"), ("established", "Established"), ("other", "Other TCP")],
            "all",
        )
        self.state_pills.changed.connect(self._set_state)
        controls.addWidget(self.state_pills)
        controls.addStretch(1)
        root.addLayout(controls)
        root.addSpacing(12)

        self.count = QLabel("")
        self.count.setFont(semibold(11))
        self.count.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.count)
        root.addSpacing(4)

        self.table = FactsTable(
            ["Process", "PID", "Protocol", "Local address", "Remote address", "State", "First seen", "Last seen"],
            [190, 70, 70, 190, 210, 130, 180, 180],
        )
        self.table.itemDoubleClicked.connect(self._open_row)
        root.addWidget(self.table)

    def _on_search(self, _text: str) -> None:
        self.search_text = self.search.text.lower()
        self._refresh()

    def _set_protocol(self, key: str) -> None:
        self.protocol = key
        self._refresh()

    def _set_state(self, key: str) -> None:
        self.state = key
        self._refresh()

    def _open_row(self, item) -> None:
        if item is None or self.snapshot is None:
            return
        row = item.row()
        pid = self.table.item(row, 1)
        created = self.table.item(row, 0)
        if pid is None or created is None:
            return
        try:
            key = (int(pid.text()), int(created.data(Qt.ItemDataRole.UserRole)))
        except (ValueError, TypeError):
            return
        if key[0] in self.snapshot.by_pid:
            self.open_process.emit(key)

    def set_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        self._refresh()

    def _matches(self, conn) -> bool:
        if self.protocol != "all" and conn.protocol != self.protocol:
            return False
        if self.state == "listening" and conn.category != "LISTENING":
            return False
        if self.state == "established" and conn.category != "ESTABLISHED":
            return False
        if self.state == "other" and conn.category != "OTHER_TCP":
            return False
        if self.search_text:
            proc = self.snapshot.by_pid.get(conn.pid) if conn.pid is not None else None
            haystack = " ".join(str(part) for part in (
                proc.display_name if proc else "", conn.pid or "", conn.protocol,
                conn.local_ip, conn.local_port, conn.remote_ip or "", conn.remote_port or "", conn.state,
            )).lower()
            if self.search_text not in haystack:
                return False
        return True

    def _refresh(self) -> None:
        if self.snapshot is None:
            return
        prepared: list[tuple[list[str], object]] = []
        for conn in self.snapshot.connections:
            if not self._matches(conn):
                continue
            proc = self.snapshot.by_pid.get(conn.pid) if conn.pid is not None else None
            key = (conn.protocol, conn.local_ip, conn.local_port, conn.remote_ip,
                   conn.remote_port, conn.state, conn.pid, conn.create_time_us)
            try:
                first, last = self.main_window.history.first_last("connection", key)
            except Exception:
                first, last = None, None
            prepared.append(([
                proc.display_name if proc else "Not available",
                conn.pid if conn.pid is not None else "Not available",
                conn.protocol,
                conn.local_address,
                conn.remote_address,
                conn.state or "Not available",
                format_timestamp(first)[:16],
                format_timestamp(last)[:16],
            ], conn.create_time_us))
        signature = tuple(tuple(values) for values, _ in prepared)
        if signature == getattr(self, "_row_signature", None):
            return
        self._row_signature = signature
        self.table.begin_batch()
        self.table.clear_rows()
        for values, created in prepared:
            row = self.table.add_row(values)
            self.table.item(row, 0).setData(Qt.ItemDataRole.UserRole, created)
        self.table.end_batch()
        self.count.setText(f"Showing {len(prepared)} of {len(self.snapshot.connections)} connections")
