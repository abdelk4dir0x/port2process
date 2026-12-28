"""Full, calm investigation of a port and the process that owns it."""

from __future__ import annotations

import os
from typing import Any, Optional

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtGui import QBrush, QClipboard, QColor, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.availability import (
    AVAILABLE,
    NOT_AVAILABLE,
    NOT_CHECKED,
    format_duration,
    format_timestamp,
)
from ...core.enumeration import descendants
from ...core.filemeta import file_size, human_size, version_info
from ...core.models import LISTENING, PortEntry, ProcessSnapshot, Snapshot
from ..icons import icon
from ..theme import ACCENT_TINT, FAINT, INK, MUTED, SURFACE, bold, regular, semibold
from ..widgets_table import FactsTable
from ..widgets_tree import ProcessNode, SoftTreeWidget


class DetailRow(QWidget):
    def __init__(self, key: str, value: str = NOT_AVAILABLE, key_width: int = 176) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 3, 0, 3)
        layout.setSpacing(12)
        self.key = QLabel(key)
        self.key.setFont(semibold(11))
        self.key.setStyleSheet(f"color: {MUTED};")
        self.key.setFixedWidth(key_width)
        self.value = QLabel(value)
        self.value.setFont(regular(12))
        self.value.setStyleSheet(f"color: {INK};")
        self.value.setWordWrap(True)
        self.value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.key)
        layout.addWidget(self.value, 1)

    def set_value(self, value: Any) -> None:
        self.value.setText(str(value) if value not in (None, "") else NOT_AVAILABLE)

    def value_text(self) -> str:
        return self.value.text()


class Section(QWidget):
    def __init__(self, letter: str, title: str) -> None:
        super().__init__()
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setSpacing(9)
        heading = QLabel(f"{letter}    {title}")
        heading.setFont(bold(13))
        heading.setStyleSheet(f"color: {INK};")
        self.layout.addWidget(heading)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 2, 0, 0)
        self.body_layout.setSpacing(5)
        self.layout.addWidget(self.body)


class PortInvestigationPage(QWidget):
    open_process = Signal(object)
    open_port = Signal(object)
    export_requested = Signal(object)

    def __init__(self, main_window, process_mode: bool = False) -> None:
        super().__init__()
        self.main_window = main_window
        self.process_mode = process_mode
        self.context: dict[str, Any] = {}
        self.snapshot: Optional[Snapshot] = None
        self.selected_key: Optional[tuple[int, int]] = None
        self._verification: dict[tuple, dict] = {}
        self._build()

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 0)
        root.setSpacing(0)

        header = QHBoxLayout()
        title = QLabel("Process investigation" if self.process_mode else "Port investigation")
        title.setFont(bold(28))
        title.setStyleSheet(f"color: {INK};")
        header.addWidget(title)
        header.addStretch(1)
        for text, slot, name in (
            ("Open file location", self._open_location, "folder"),
            ("Copy path", self._copy_path, "copy"),
            ("Copy hash", self._copy_hash, "copy"),
            ("Export", self._export, "export"),
        ):
            button = QPushButton(f" {text}")
            button.setObjectName("ghost")
            button.setIcon(icon(name, INK, 15))
            button.clicked.connect(slot)
            header.addWidget(button)
        root.addLayout(header)
        root.addSpacing(8)

        self.subtitle = QLabel("")
        self.subtitle.setFont(regular(11))
        self.subtitle.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.subtitle)
        root.addSpacing(16)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.content = QWidget()
        self.content.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content)
        self.content_layout.setContentsMargins(2, 2, 16, 40)
        self.content_layout.setSpacing(30)
        self.scroll.setWidget(self.content)
        root.addWidget(self.scroll)

        self.sec_port = Section("A", "Port details")
        self.port_rows = {
            "local": DetailRow("Local address"),
            "port": DetailRow("Port"),
            "protocol": DetailRow("Protocol"),
            "state": DetailRow("State"),
            "pid": DetailRow("Owning PID"),
            "instance": DetailRow("Process instance"),
            "observed": DetailRow("Observation time"),
        }
        for row in self.port_rows.values():
            self.sec_port.body_layout.addWidget(row)
        self.socket_table = FactsTable(
            ["Local", "Remote address", "Remote port", "State", "Owner PID"],
            [190, 210, 110, 150, 100], fixed_height=True,
        )
        self.socket_caption = QLabel("Sockets currently on this port")
        self.socket_caption.setFont(semibold(11))
        self.socket_caption.setStyleSheet(f"color: {MUTED};")
        self.sec_port.body_layout.addSpacing(8)
        self.sec_port.body_layout.addWidget(self.socket_caption)
        self.sec_port.body_layout.addWidget(self.socket_table)
        self.content_layout.addWidget(self.sec_port)

        self.sec_exe = Section("B", "The executable and its process")
        self.exe_rows = {
            "name": DetailRow("Name"),
            "path": DetailRow("Full path"),
            "size": DetailRow("File size"),
            "version": DetailRow("Version"),
            "publisher": DetailRow("Publisher"),
            "description": DetailRow("Description"),
            "cmd": DetailRow("Command line"),
            "user": DetailRow("User"),
            "created": DetailRow("Created"),
            "parent": DetailRow("Parent PID"),
            "sha": DetailRow("SHA-256"),
            "signature": DetailRow("Digital signature"),
        }
        for row in self.exe_rows.values():
            self.sec_exe.body_layout.addWidget(row)
        self.content_layout.addWidget(self.sec_exe)

        self.sec_tree = Section("C", "Process tree")
        tree_head = QHBoxLayout()
        tree_note = QLabel("Ancestors above · selected process highlighted · descendants below")
        tree_note.setFont(regular(10))
        tree_note.setStyleSheet(f"color: {FAINT};")
        tree_head.addWidget(tree_note)
        tree_head.addStretch(1)
        for label, slot in (("Expand all", self._expand_all), ("Collapse all", self._collapse_all)):
            button = QPushButton(label)
            button.setObjectName("ghost")
            button.clicked.connect(slot)
            tree_head.addWidget(button)
        self.sec_tree.body_layout.addLayout(tree_head)
        self.tree = SoftTreeWidget(
            ("Process", "PID", "Relation", "Sockets", "Listening ports", "Created"),
            [260, 70, 100, 70, 180, 160],
        )
        self.tree.itemSelectionChanged.connect(self._on_tree_selected)
        self.sec_tree.body_layout.addWidget(self.tree)
        self.selected_caption = QLabel("Selected process")
        self.selected_caption.setFont(semibold(11))
        self.selected_caption.setStyleSheet(f"color: {MUTED};")
        self.sec_tree.body_layout.addSpacing(8)
        self.sec_tree.body_layout.addWidget(self.selected_caption)
        self.selected_rows = {
            "name": DetailRow("Process"),
            "pid": DetailRow("PID"),
            "relation": DetailRow("Relation"),
            "path": DetailRow("Path"),
            "user": DetailRow("User"),
            "created": DetailRow("Created"),
            "network": DetailRow("Network activity"),
        }
        for row in self.selected_rows.values():
            self.sec_tree.body_layout.addWidget(row)
        self.content_layout.addWidget(self.sec_tree)

        self.sec_other = Section("D", "Other network activity")
        self.other_table = FactsTable(
            ["Process", "Protocol", "Local", "Remote", "State"],
            [200, 80, 210, 210, 140], fixed_height=True,
        )
        self.sec_other.body_layout.addWidget(self.other_table)
        self.content_layout.addWidget(self.sec_other)

        self.sec_history = Section("E", "History")
        self.history_rows = {
            "process": DetailRow("Process first seen"),
            "process_last": DetailRow("Process last seen"),
            "port": DetailRow("Port first seen"),
            "port_last": DetailRow("Port last seen"),
        }
        for row in self.history_rows.values():
            self.sec_history.body_layout.addWidget(row)
        note = QLabel("Covers monitoring periods only. A ~2s refresh can miss very short-lived connections.")
        note.setFont(regular(10))
        note.setStyleSheet(f"color: {FAINT};")
        note.setWordWrap(True)
        self.sec_history.body_layout.addSpacing(4)
        self.sec_history.body_layout.addWidget(note)
        self.content_layout.addWidget(self.sec_history)

    # ------------------------------------------------------------------- data
    def set_context(self, context: dict) -> None:
        self.context = dict(context)

    def set_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        self._refresh()

    def on_verified(self, token, result: dict) -> None:
        proc = self._target_process()
        if token and proc and proc.exe and token[2] == proc.exe:
            self._verification[token] = result
            self._refresh_exe()

    def on_shown(self) -> None:
        self.scroll.verticalScrollBar().setValue(0)

    def _target_entry(self) -> Optional[PortEntry]:
        entry = self.context.get("entry")
        if entry is not None and self.snapshot:
            for candidate in self.snapshot.port_entries:
                if candidate.endpoint == entry.endpoint and candidate.pid == entry.pid and candidate.create_time_us == entry.create_time_us:
                    return candidate
        return entry

    def _target_key(self) -> Optional[tuple[int, int]]:
        if self.process_mode:
            key = self.context.get("process_key")
            return tuple(key) if key else None
        entry = self._target_entry()
        return (entry.pid, entry.create_time_us) if entry and entry.pid is not None and entry.create_time_us is not None else None

    def _target_process(self) -> Optional[ProcessSnapshot]:
        key = self._target_key()
        return self.snapshot.by_pid.get(key[0]) if (key and self.snapshot and key[0] in self.snapshot.by_pid) else None

    # ---------------------------------------------------------------- refresh
    def _refresh(self) -> None:
        if self.snapshot is None:
            return
        self.content.setUpdatesEnabled(False)
        entry = self._target_entry()
        proc = self._target_process()
        self.sec_port.setVisible(not self.process_mode)
        self.subtitle.setText(
            f"{entry.protocol} {', '.join(entry.addresses)}:{entry.local_port} · observed at {format_timestamp(self.snapshot.timestamp)}"
            if entry and not self.process_mode
            else f"PID {proc.pid if proc else NOT_AVAILABLE} · observed at {format_timestamp(self.snapshot.timestamp)}"
        )
        if not self.process_mode:
            self._refresh_port(entry)
        self._refresh_exe()
        self._refresh_tree()
        self._refresh_other()
        self._refresh_history()
        self.content.setUpdatesEnabled(True)

    def _refresh_port(self, entry: Optional[PortEntry]) -> None:
        if entry is None:
            for row in self.port_rows.values():
                row.set_value(NOT_AVAILABLE)
            self.socket_table.clear_rows()
            return
        self.port_rows["local"].set_value(", ".join(entry.addresses))
        self.port_rows["port"].set_value(entry.local_port)
        self.port_rows["protocol"].set_value(entry.protocol)
        self.port_rows["state"].set_value(entry.state)
        self.port_rows["pid"].set_value(entry.pid if entry.pid is not None else NOT_AVAILABLE)
        self.port_rows["instance"].set_value(
            format_timestamp(entry.create_time_us / 1_000_000) if entry.create_time_us and entry.create_time_us > 0 else NOT_AVAILABLE
        )
        self.port_rows["observed"].set_value(format_timestamp(self.snapshot.timestamp))
        self.socket_table.clear_rows()
        for conn in entry.connections:
            self.socket_table.add_row([
                conn.local_address,
                conn.remote_ip or NOT_AVAILABLE,
                conn.remote_port if conn.remote_port is not None else NOT_AVAILABLE,
                conn.state or NOT_AVAILABLE,
                conn.pid if conn.pid is not None else NOT_AVAILABLE,
            ])

    def _refresh_exe(self) -> None:
        proc = self._target_process()
        if proc is None:
            for row in self.exe_rows.values():
                row.set_value(NOT_AVAILABLE)
            return
        path = proc.exe
        size, size_status = file_size(path)
        meta = version_info(path)
        self.exe_rows["name"].set_value(proc.display_name)
        self.exe_rows["path"].set_value(path or proc.exe_status)
        self.exe_rows["size"].set_value(human_size(size) if size is not None else size_status)
        self.exe_rows["version"].set_value(meta["FileVersion"])
        self.exe_rows["publisher"].set_value(meta["CompanyName"])
        self.exe_rows["description"].set_value(meta["FileDescription"])
        self.exe_rows["cmd"].set_value(proc.command_line)
        self.exe_rows["user"].set_value(proc.username or proc.user_status)
        self.exe_rows["created"].set_value(
            format_timestamp(proc.create_time_us / 1_000_000) if proc.create_time_us > 0 else proc.start_status
        )
        self.exe_rows["parent"].set_value(
            f"{proc.parent_pid}" if proc.parent_pid is not None else proc.parent_status
        )

        entry = self._target_entry()
        sha = entry.sha256 if entry and entry.sha256 else None
        signature = entry.signature_result if entry and entry.signature_result != NOT_CHECKED else NOT_CHECKED
        sig_status = entry.signature_status if entry else NOT_CHECKED
        for token, result in self._verification.items():
            if proc.exe and token[2] == proc.exe:
                sha = result.get("sha256")
                signature = result.get("signature_result", NOT_AVAILABLE)
                sig_status = result.get("signature_status", NOT_AVAILABLE)
        self.exe_rows["sha"].set_value(sha or (entry.hash_status if entry else NOT_CHECKED))
        self.exe_rows["signature"].set_value(
            f"{signature}  ·  {sig_status}" if signature != NOT_CHECKED else NOT_CHECKED
        )

    # ------------------------------------------------------------------- tree
    def _refresh_tree(self) -> None:
        proc = self._target_process()
        if proc is None or self.snapshot is None:
            self.tree.clear()
            return
        signature = (
            tuple(sorted((p.key, p.parent_pid, p.gone) for p in self.snapshot.processes.values())),
            proc.key,
        )
        if signature == getattr(self, "_tree_signature", None) and self.tree.topLevelItemCount():
            return  # same tree: do not touch it, do not move the user's scroll

        self._tree_signature = signature
        expanded = {item.process_key for item in self._iter_items() if item.isExpanded()}
        selected = self.selected_key
        tree_scroll = self.tree.verticalScrollBar().value()
        page_scroll = self.scroll.verticalScrollBar().value()

        counts: dict[tuple[int, int], int] = {}
        listening: dict[tuple[int, int], set[int]] = {}
        for conn in self.snapshot.connections:
            key = (conn.pid, conn.create_time_us)
            if key[0] is None or key[1] is None:
                continue
            counts[key] = counts.get(key, 0) + 1
            if conn.category == LISTENING:
                listening.setdefault(key, set()).add(conn.local_port)

        chain = self._ancestry(proc)
        ancestors = {p.key for p in chain[:-1]}
        target_key = proc.key

        self.tree.setUpdatesEnabled(False)
        self.tree.clear()
        root = self._node(chain[0], "Ancestor" if len(chain) > 1 else "Selected",
                          ancestors, target_key, counts, listening)
        self.tree.addTopLevelItem(root)
        visited = {chain[0].pid}
        self._add_children(root, chain[0], ancestors, target_key, counts, listening, visited)

        target_item = self._find_item(self.tree.invisibleRootItem(), target_key)
        for item in self._iter_items():
            item.setExpanded(item.process_key in expanded or (item is target_item and not expanded))
        item = self._find_item(self.tree.invisibleRootItem(), selected) if selected else None
        self.tree.setCurrentItem(item or target_item)
        self.tree.setUpdatesEnabled(True)
        QTimer.singleShot(0, lambda: (
            self.tree.verticalScrollBar().setValue(tree_scroll),
            self.scroll.verticalScrollBar().setValue(page_scroll),
        ))

    def _node(self, proc: ProcessSnapshot, relation: str, ancestors: set,
              target_key: tuple[int, int], counts: dict, listening: dict) -> QTreeWidgetItem:
        key = proc.key
        ports = ", ".join(str(port) for port in sorted(listening.get(key, ()))) or NOT_AVAILABLE
        values = [
            proc.display_name + (" (exited)" if proc.gone else ""),
            str(proc.pid),
            relation,
            str(counts.get(key, 0)),
            ports,
            format_timestamp(proc.create_time_us / 1_000_000) if proc.create_time_us > 0 else proc.start_status,
        ]
        item = QTreeWidgetItem(values)
        item.process_key = key
        item.setFont(0, semibold(11))
        tint = ACCENT_TINT if key == target_key else ("#F6F6F8" if key in ancestors else None)
        if tint:
            for column in range(len(values)):
                item.setBackground(column, QBrush(QColor(tint)))
        return item

    def _expand_all(self) -> None:
        for item in self._iter_items():
            item.setExpanded(True)

    def _collapse_all(self) -> None:
        for item in self._iter_items():
            item.setExpanded(False)

    def _iter_items(self):
        stack = [self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount())]
        while stack:
            item = stack.pop()
            if item is None:
                continue
            yield item
            stack.extend(item.child(i) for i in range(item.childCount()))

    @staticmethod
    def _find_item(parent: QTreeWidgetItem, key: tuple[int, int]):
        for i in range(parent.childCount()):
            item = parent.child(i)
            if getattr(item, "process_key", None) == key:
                return item
            found = PortInvestigationPage._find_item(item, key)
            if found:
                return found
        return None

    def _ancestry(self, proc: ProcessSnapshot) -> list[ProcessSnapshot]:
        chain = [proc]
        seen = {proc.pid}
        current = proc
        while current.parent_pid is not None and current.parent_pid in self.snapshot.by_pid:
            parent = self.snapshot.by_pid[current.parent_pid]
            if parent.pid in seen:
                break
            chain.append(parent)
            seen.add(parent.pid)
            current = parent
        return list(reversed(chain))

    def _add_children(self, item: QTreeWidgetItem, proc: ProcessSnapshot, ancestors: set,
                      target_key: tuple[int, int], counts: dict, listening: dict,
                      visited: set[int]) -> None:
        children = [p for p in self.snapshot.processes.values()
                    if p.parent_pid == proc.pid and p.pid not in visited]
        children.sort(key=lambda p: (p.key != target_key, p.display_name.lower()))
        for child in children:
            visited.add(child.pid)
            if child.key == target_key:
                relation = "Selected"
            elif child.key in ancestors:
                relation = "Ancestor"
            elif proc.key == target_key:
                relation = "Child"
            else:
                relation = "Descendant"
            node = self._node(child, relation, ancestors, target_key, counts, listening)
            item.addChild(node)
            self._add_children(node, child, ancestors, target_key, counts, listening, visited)

    def _on_tree_selected(self) -> None:
        items = self.tree.selectedItems()
        if not items:
            return
        key = getattr(items[0], "process_key", None)
        self.selected_key = key
        proc = self.snapshot.by_pid.get(key[0]) if key and self.snapshot and key[0] in self.snapshot.by_pid else None
        if proc is None:
            for row in self.selected_rows.values():
                row.set_value("No longer present in the latest observation")
            return
        self.selected_rows["name"].set_value(proc.display_name)
        self.selected_rows["pid"].set_value(proc.pid)
        self.selected_rows["relation"].set_value(items[0].text(2) or NOT_AVAILABLE)
        self.selected_rows["path"].set_value(proc.exe or proc.exe_status)
        self.selected_rows["user"].set_value(proc.username or proc.user_status)
        self.selected_rows["created"].set_value(format_timestamp(proc.create_time_us / 1_000_000) if proc.create_time_us > 0 else proc.start_status)
        conns = [c for c in self.snapshot.connections if (c.pid, c.create_time_us) == proc.key]
        listening = [c for c in conns if c.category == "LISTENING"]
        self.selected_rows["network"].set_value(
            f"{len(conns)} connection(s); {len(listening)} listening"
            if conns else "No sockets in the latest observation"
        )

    # --------------------------------------------------------- other + history
    def _refresh_other(self) -> None:
        self.other_table.clear_rows()
        proc = self._target_process()
        if proc is None or self.snapshot is None:
            return
        keys = {proc.key} | {p.key for p in descendants(self.snapshot, proc.pid)}
        for conn in self.snapshot.connections:
            if (conn.pid, conn.create_time_us) not in keys:
                continue
            owner = self.snapshot.by_pid.get(conn.pid)
            self.other_table.add_row([
                owner.display_name if owner else NOT_AVAILABLE,
                conn.protocol,
                conn.local_address,
                conn.remote_address,
                conn.state or NOT_AVAILABLE,
            ])

    def _refresh_history(self) -> None:
        proc = self._target_process()
        key = proc.key if proc else None
        first, last = self.main_window.history.first_last("process", key) if key else (None, None)
        self.history_rows["process"].set_value(format_timestamp(first))
        self.history_rows["process_last"].set_value(format_timestamp(last))
        entry = self._target_entry()
        ekey = (entry.protocol, ",".join(entry.addresses), entry.local_port, entry.pid, entry.create_time_us) if entry else None
        first, last = self.main_window.history.first_last("port", ekey) if ekey else (None, None)
        self.history_rows["port"].set_value(format_timestamp(first))
        self.history_rows["port_last"].set_value(format_timestamp(last))

    # ----------------------------------------------------------- quick actions
    def _target_path(self) -> str | None:
        proc = self._target_process()
        return proc.exe if proc else None

    def _open_location(self) -> None:
        path = self._target_path()
        if path and os.path.isfile(path) and os.name == "nt":
            os.startfile(os.path.dirname(path))

    def _copy_path(self) -> None:
        path = self._target_path()
        if path:
            QGuiApplication.clipboard().setText(path)

    def _copy_hash(self) -> None:
        entry = self._target_entry()
        if entry and entry.sha256:
            QGuiApplication.clipboard().setText(entry.sha256)

    def _export(self) -> None:
        self.export_requested.emit(self._export_payload())

    def _export_payload(self) -> dict:
        return {
            "kind": "process" if self.process_mode else "port",
            "entry": self._target_entry(),
            "process": self._target_process(),
            "snapshot": self.snapshot,
        }
