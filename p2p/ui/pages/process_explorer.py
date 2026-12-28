"""Live process tree with real parent/child relationships and socket counts."""

from __future__ import annotations

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...core.availability import NOT_AVAILABLE, format_timestamp
from ...core.models import LISTENING, ProcessSnapshot, Snapshot
from ..theme import INK, MUTED, bold, regular, semibold
from ..widgets import PillGroup, SearchField
from ..widgets_tree import SoftTreeWidget


class ExplorerNode(QTreeWidgetItem):
    def __init__(self, proc: ProcessSnapshot, values: list[str]) -> None:
        super().__init__(values)
        self.process_key = (proc.pid, proc.create_time_us)
        self.setFont(0, semibold(11))


class ProcessExplorerPage(QWidget):
    open_process = Signal(object)

    def __init__(self, main_window) -> None:
        super().__init__()
        self.main_window = main_window
        self.snapshot: Snapshot | None = None
        self.mode = "all"
        self.search_text = ""
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 0)
        root.setSpacing(0)
        title = QLabel("Process explorer")
        title.setFont(bold(30))
        title.setStyleSheet(f"color: {INK};")
        root.addWidget(title)
        subtitle = QLabel("A live tree built only from real parent/child relationships.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {MUTED};")
        root.addSpacing(3)
        root.addWidget(subtitle)
        root.addSpacing(20)

        controls = QHBoxLayout()
        controls.setSpacing(14)
        self.search = SearchField("Search name, PID, path, user…", 380)
        self.search.textChanged.connect(self._on_search)
        controls.addWidget(self.search)
        self.pills = PillGroup([("all", "All"), ("sockets", "With sockets"), ("listening", "Listening")], "all")
        self.pills.changed.connect(self._set_mode)
        controls.addWidget(self.pills)
        controls.addStretch(1)
        investigate = QPushButton(" Investigate selected")
        investigate.setObjectName("primary")
        investigate.clicked.connect(self._investigate_selected)
        controls.addWidget(investigate)
        root.addLayout(controls)
        root.addSpacing(12)

        self.count = QLabel("")
        self.count.setFont(semibold(11))
        self.count.setStyleSheet(f"color: {MUTED};")
        root.addWidget(self.count)
        root.addSpacing(4)

        self.tree = SoftTreeWidget(
            ("Process", "PID", "Parent", "Sockets", "Listening ports", "User", "Path", "Created"),
            [250, 70, 70, 70, 190, 190, 330, 160],
        )
        self.tree.itemDoubleClicked.connect(lambda *_: self._investigate_selected())
        self.tree.currentItemChanged.connect(lambda *_: self._update_buttons())
        root.addWidget(self.tree)

    def _on_search(self, _text: str) -> None:
        self.search_text = self.search.text.lower()
        self._apply_visibility()

    def _set_mode(self, key: str) -> None:
        self.mode = key
        self._apply_visibility()

    def _investigate_selected(self) -> None:
        items = self.tree.selectedItems()
        if items:
            self.open_process.emit(getattr(items[0], "process_key", None))

    def _update_buttons(self) -> None:
        pass

    # ------------------------------------------------------------------- data
    def set_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        socket_counts: dict[tuple[int, int], int] = {}
        listening: dict[tuple[int, int], set[int]] = {}
        for conn in snapshot.connections:
            key = (conn.pid, conn.create_time_us)
            if key[0] is None or key[1] is None:
                continue
            socket_counts[key] = socket_counts.get(key, 0) + 1
            if conn.category == LISTENING:
                listening.setdefault(key, set()).add(conn.local_port)

        signature = tuple(
            (p.key, p.parent_pid, p.gone, socket_counts.get(p.key, 0),
             tuple(sorted(listening.get(p.key, ()))))
            for p in snapshot.processes.values()
        )
        if signature == getattr(self, "_tree_signature", None):
            return  # nothing a user can see has changed
        self._tree_signature = signature

        expanded = {item.process_key for item in self._iter_items() if item.isExpanded()}
        current = getattr(self.tree.currentItem(), "process_key", None)
        tree_scroll = self.tree.verticalScrollBar().value()
        self.tree.setUpdatesEnabled(False)
        self.tree.clear()

        parented = {p.parent_pid for p in snapshot.processes.values() if p.parent_pid is not None}
        roots = [p for p in snapshot.processes.values() if p.pid not in parented]
        roots.sort(key=lambda p: p.display_name.lower())
        visited: set[int] = set()
        for proc in roots:
            node = self._make_node(proc, socket_counts, listening)
            self.tree.addTopLevelItem(node)
            visited.add(proc.pid)
            self._add_children(node, proc, socket_counts, listening, visited)
        for proc in sorted(snapshot.processes.values(), key=lambda p: p.display_name.lower()):
            if proc.pid not in visited:
                node = self._make_node(proc, socket_counts, listening)
                self.tree.addTopLevelItem(node)
                visited.add(proc.pid)
                self._add_children(node, proc, socket_counts, listening, visited)

        for item in self._iter_items():
            item.setExpanded(item.process_key in expanded or (current is not None and item.process_key == current))
        if current:
            self.tree.setCurrentItem(self._find_item(self.tree.invisibleRootItem(), current))
        self.tree.setUpdatesEnabled(True)
        self.count.setText(f"{len(snapshot.processes)} processes · {len(snapshot.connections)} sockets")
        self._apply_visibility()
        QTimer.singleShot(0, lambda: self.tree.verticalScrollBar().setValue(tree_scroll))

    def _make_node(self, proc: ProcessSnapshot, counts: dict, listening: dict) -> ExplorerNode:
        key = proc.key
        ports = ", ".join(str(p) for p in sorted(listening.get(key, ()))) or NOT_AVAILABLE
        values = [
            proc.display_name + (" (no longer present)" if proc.gone else ""),
            str(proc.pid),
            str(proc.parent_pid) if proc.parent_pid is not None else NOT_AVAILABLE,
            str(counts.get(key, 0)),
            ports,
            proc.username or proc.user_status,
            proc.exe or proc.exe_status,
            format_timestamp(proc.create_time_us / 1_000_000) if proc.create_time_us > 0 else proc.start_status,
        ]
        return ExplorerNode(proc, values)

    def _add_children(self, item: QTreeWidgetItem, proc: ProcessSnapshot, counts: dict,
                      listening: dict, visited: set[int]) -> None:
        children = [p for p in self.snapshot.processes.values() if p.parent_pid == proc.pid and p.pid not in visited]
        children.sort(key=lambda p: p.display_name.lower())
        for child in children:
            visited.add(child.pid)
            node = self._make_node(child, counts, listening)
            item.addChild(node)
            self._add_children(node, child, counts, listening, visited)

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
            found = ProcessExplorerPage._find_item(item, key)
            if found:
                return found
        return None

    def _apply_visibility(self) -> None:
        if self.snapshot is None:
            return
        matching: set[tuple[int, int]] = set()
        for proc in self.snapshot.processes.values():
            haystack = " ".join(str(part) for part in (
                proc.display_name, proc.pid, proc.exe or "", proc.username or "", proc.parent_pid or "",
            )).lower()
            sockets = any((c.pid, c.create_time_us) == proc.key for c in self.snapshot.connections)
            listening = any((c.pid, c.create_time_us) == proc.key and c.category == LISTENING
                            for c in self.snapshot.connections)
            if self.mode == "sockets" and not sockets:
                continue
            if self.mode == "listening" and not listening:
                continue
            if self.search_text and self.search_text not in haystack:
                continue
            matching.add(proc.key)
            # keep ancestors visible so the tree still reads correctly
            current = proc
            seen_ancestors = {proc.key}
            while (current.parent_pid is not None
                   and current.parent_pid in self.snapshot.by_pid
                   and current.parent_pid not in {p[0] for p in seen_ancestors}):
                parent = self.snapshot.by_pid[current.parent_pid]
                if parent.key in seen_ancestors:
                    break
                seen_ancestors.add(parent.key)
                matching.add(parent.key)
                current = parent
        for item in self._iter_items():
            item.setHidden(item.process_key not in matching)
