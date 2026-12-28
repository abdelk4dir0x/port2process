"""Default landing page: calm, airy cards that tell each port's story."""

from __future__ import annotations

import html
import time
from collections import Counter
from typing import Any

from PySide6.QtCore import QFileInfo, QTimer, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QFileIconProvider
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core.availability import NOT_AVAILABLE, format_count, format_duration, format_timestamp
from ...core.models import (
    ESTABLISHED,
    LISTENING,
    OTHER_TCP,
    UDP_CATEGORY,
    PortEntry,
    Snapshot,
)
from ..icons import icon
from ..theme import FAINT, INK, MUTED, SURFACE, SURFACE_HOVER, apply_shadow, bold, regular, semibold
from ..widgets import EmptyState, PillGroup, SearchField, SectionLabel

_ICON_CACHE: dict[str, QIcon] = {}
_PIXMAP_CACHE: dict[str, QPixmap] = {}
_WAIT_STATES = {"TIME_WAIT", "CLOSE_WAIT", "FIN_WAIT1", "FIN_WAIT2", "CLOSING", "LAST_ACK", "CLOSE", "CLOSED"}
_OPENING_STATES = {"SYN_SENT", "SYN_RECV", "NEW"}


def _app_icon(path: str | None) -> QIcon:
    """Real file icon from the shell. Never fabricate a process identity."""
    fallback = icon("process", MUTED, 22)
    if not path:
        return fallback
    if path in _ICON_CACHE:
        return _ICON_CACHE[path]
    try:
        info = QFileInfo(path)
        result = QFileIconProvider().icon(info) if info.exists() else QIcon()
        if result.isNull():
            result = fallback
    except (OSError, TypeError, ValueError):
        result = fallback
    _ICON_CACHE[path] = result
    return result


def _app_pixmap(path: str | None, size: int = 30) -> QPixmap:
    """QIcon.pixmap() is surprisingly expensive; cache the rendered result."""
    key = f"{path or ''}|{size}"
    if key not in _PIXMAP_CACHE:
        _PIXMAP_CACHE[key] = _app_icon(path).pixmap(size, size)
    return _PIXMAP_CACHE[key]


def _set_text(label: QLabel, value: str) -> None:
    """Avoid a repaint when the measured value has not changed."""
    if label.text() != value:
        label.setText(value)


def _esc(value: object) -> str:
    text = str(value)
    if "&" in text or "<" in text or ">" in text or '"' in text:
        return html.escape(text)
    return text


def _fact(count: int, rest: str) -> str:
    # Plain text: rich-text QLabels with word-wrap misreport height in Qt and
    # visually overlap neighbouring lines.
    return f"·  {count} {rest}"


def _plain(text: str) -> str:
    return f"·  {text}"


def _badge(text: str, tint: str = SURFACE, color: str = INK) -> str:
    return (
        f'QFrame {{ background: {tint}; border-radius: 9px; }} '
        f'QLabel {{ color: {color}; padding: 3px 9px; background: transparent; }}'
    )


class MiniBadge(QFrame):
    def __init__(self, text: str, tint: str = SURFACE, color: str = INK) -> None:
        super().__init__()
        self.setStyleSheet(_badge(text, tint, color))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel(text)
        label.setFont(semibold(10))
        self.label = label
        layout.addWidget(label)

    def set_text(self, text: str) -> None:
        if self.label.text() != text:
            self.label.setText(text)


class PortStrip(QWidget):
    """One compact row of every open port with a built-in overflow button."""

    port_clicked = Signal(str, int)

    def __init__(self) -> None:
        super().__init__()
        self.buttons: dict[tuple[str, int], QPushButton] = {}
        self._signature: tuple | None = None
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setFixedHeight(36)
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.chips = QHBoxLayout(self.container)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chips.setSpacing(6)
        self.chips.addStretch(1)
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        for text, amount, tooltip in (("‹", -360, "Scroll ports left"), ("›", 360, "Scroll ports right")):
            button = QPushButton(text)
            button.setObjectName("ghost")
            button.setFixedSize(30, 30)
            button.setToolTip(tooltip)
            button.clicked.connect(lambda _=False, step=amount: self.scroll.horizontalScrollBar().setValue(
                self.scroll.horizontalScrollBar().value() + step))
            layout.addWidget(button)

    def set_ports(self, ports: list[tuple[str, int, str, int]]) -> None:
        signature = tuple((protocol, port, count) for protocol, port, _ip, count in ports)
        if signature == self._signature:
            return
        self._signature = signature
        position = self.scroll.horizontalScrollBar().value()
        for button in self.buttons.values():
            self.chips.removeWidget(button)
            button.setParent(None)
            button.deleteLater()
        self.buttons.clear()
        for protocol, port, ip, count in ports:
            button = QPushButton(f"{port} · {protocol}")
            button.setObjectName("portChip")
            button.setFont(semibold(11))
            button.setToolTip(f"{protocol} {ip}:{port} · {count} port entry{'ies' if count != 1 else ''}")
            button.clicked.connect(lambda _=False, p=port, proto=protocol: self.port_clicked.emit(proto, p))
            self.chips.insertWidget(self.chips.count() - 1, button)
            button.show()  # widgets added before the window is shown stay hidden otherwise
            self.buttons[(protocol, port)] = button
        QTimer.singleShot(0, lambda: self.scroll.horizontalScrollBar().setValue(position))


class PortCard(QFrame):
    """One process instance's presence on one local port."""

    clicked = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.entry: PortEntry | None = None
        self.setObjectName("portCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setStyleSheet(
            """
            QFrame#portCard {
                background: #FFFFFF;
                border: 1px solid #F0F0F3;
                border-radius: 20px;
            }
            QFrame#portCard:hover { background: #FAFAFC; border-color: #E6E6ED; }
            QFrame#portCard[focused="true"] { background: #F2F3FF; border-color: #C9CDFF; }
            QLabel { background: transparent; }
            """
        )
        # No per-card QGraphicsEffect: with 100+ cards it corrupts rendering
        # and costs frame time. Elevation comes from spacing + a faint edge.

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(0)

        # Header: port, protocol, address, state
        head = QHBoxLayout()
        head.setSpacing(10)
        self.port_label = QLabel("—")
        self.port_label.setFont(bold(30))
        self.port_label.setStyleSheet(f"color: {INK};")
        head.addWidget(self.port_label)
        head.addSpacing(2)
        self.protocol_badge = MiniBadge("TCP")
        head.addWidget(self.protocol_badge)
        self.ip_label = QLabel(NOT_AVAILABLE)
        self.ip_label.setFont(regular(11))
        self.ip_label.setStyleSheet(f"color: {MUTED};")
        head.addWidget(self.ip_label)
        self.address_badge = MiniBadge("")
        head.addWidget(self.address_badge)
        head.addStretch(1)
        self.state_badge = MiniBadge("LISTENING", "#EEF0FF", INK)
        head.addWidget(self.state_badge)
        root.addLayout(head)
        root.addSpacing(13)

        # Owner
        owner = QHBoxLayout()
        owner.setSpacing(11)
        self.app_icon = QLabel()
        self.app_icon.setFixedSize(30, 30)
        owner.addWidget(self.app_icon)
        owner_details = QVBoxLayout()
        owner_details.setSpacing(2)
        self.exe_label = QLabel(NOT_AVAILABLE)
        self.exe_label.setFont(semibold(13))
        owner_details.addWidget(self.exe_label)
        self.path_label = QLabel(NOT_AVAILABLE)
        self.path_label.setFont(regular(10))
        self.path_label.setStyleSheet(f"color: {FAINT};")
        owner_details.addWidget(self.path_label)
        owner.addLayout(owner_details, 1)
        self.pid_badge = MiniBadge("PID —")
        owner.addWidget(self.pid_badge)
        root.addLayout(owner)
        root.addSpacing(11)

        self.context_label = QLabel("")
        self.context_label.setFont(regular(10.5))
        self.context_label.setStyleSheet(f"color: {MUTED};")
        self.context_label.setWordWrap(True)
        root.addWidget(self.context_label)
        root.addSpacing(12)

        self.facts_title = QLabel("What is happening on this port")
        self.facts_title.setFont(semibold(10))
        self.facts_title.setStyleSheet(f"color: {FAINT};")
        root.addWidget(self.facts_title)
        root.addSpacing(5)
        self.facts: list[QLabel] = []
        for _ in range(7):
            label = QLabel("")
            label.setFont(regular(11))
            label.setStyleSheet(f"color: {INK};")
            label.setWordWrap(False)
            self.facts.append(label)
            root.addWidget(label)
        root.addSpacing(11)

        self.verify_label = QLabel("Signature: Not checked   ·   SHA-256: Not checked")
        self.verify_label.setFont(regular(10))
        self.verify_label.setStyleSheet(f"color: {FAINT};")
        root.addWidget(self.verify_label)

    # ------------------------------------------------------------------ data
    def update_entry(self, entry: PortEntry, snapshot: Snapshot | None) -> None:
        """Refresh labels only when a measured value actually changed."""
        self.entry = entry
        _set_text(self.port_label, str(entry.local_port))
        self.protocol_badge.set_text(entry.protocol)
        addresses = entry.addresses
        shown = " · ".join(addresses[:2])
        if len(addresses) > 2:
            shown += f"  +{len(addresses) - 2} more"
        _set_text(self.ip_label, _esc(shown))
        self.ip_label.setToolTip("\n".join(addresses))
        self.address_badge.setVisible(len(addresses) > 1)
        if len(addresses) > 2:
            self.address_badge.set_text(f"{len(addresses)} addresses")
        elif len(addresses) == 2:
            has6 = any(":" in address for address in addresses)
            has4 = any(":" not in address for address in addresses)
            self.address_badge.set_text("IPv4 + IPv6" if has4 and has6 else ("IPv6" if has6 else "IPv4"))
        self.state_badge.setVisible(entry.protocol != "UDP")
        if entry.protocol != "UDP":
            cats = entry.categories
            if LISTENING in cats:
                state = "LISTENING"
            elif ESTABLISHED in cats:
                state = "ESTABLISHED"
            elif OTHER_TCP in cats:
                state = next((c.state for c in entry.connections if c.category == OTHER_TCP), "OTHER")
            else:
                state = NOT_AVAILABLE
            self.state_badge.set_text(state)

        proc = entry.process
        self.app_icon.setPixmap(_app_pixmap(proc.exe if proc else None, 30))
        _set_text(self.exe_label, _esc(proc.display_name if proc else NOT_AVAILABLE))
        path = proc.exe if (proc and proc.exe) else (proc.exe_status if proc else NOT_AVAILABLE)
        user = proc.username if (proc and proc.username) else (proc.user_status if proc else NOT_AVAILABLE)
        _set_text(self.path_label, f"{_esc(str(path))}   ·   {_esc(str(user))}")
        self.path_label.setToolTip(f"Path: {path}\nUser: {user}")
        self.pid_badge.set_text(f"PID {entry.pid}" if entry.pid is not None else "PID not available")

        if proc and snapshot:
            parent = NOT_AVAILABLE
            if proc.parent_pid is not None:
                parent_proc = snapshot.by_pid.get(proc.parent_pid)
                parent = parent_proc.display_name if parent_proc else f"PID {proc.parent_pid} (no longer present)"
            children = sum(1 for p in snapshot.processes.values() if p.parent_pid == proc.pid)
            started = format_timestamp(proc.create_time_us / 1_000_000 if proc.create_time_us and proc.create_time_us > 0 else None)
            running = ""
            if proc.create_time_us and proc.create_time_us > 0 and proc.start_status == "Available":
                running = f"   ·   Running {format_duration(snapshot.timestamp - proc.create_time_us / 1_000_000)}"
            _set_text(self.context_label,
                      f"Parent: {_esc(parent)}   ·   {format_count(children, 'child process')}"
                      f"   ·   Started {_esc(started)}{_esc(running)}")
        else:
            _set_text(self.context_label, f"Owning process: {NOT_AVAILABLE}")

        lines = self._facts(entry)
        for index, label in enumerate(self.facts):
            if index < len(lines):
                _set_text(label, lines[index])
                label.setVisible(True)
            else:
                _set_text(label, "")
                label.setVisible(False)

        signature = entry.signature_result if entry.signature_result not in (None, "Not checked") else entry.signature_status
        sha = "Available" if entry.sha256 else entry.hash_status
        _set_text(self.verify_label, f"Signature: {_esc(str(signature))}   ·   SHA-256: {_esc(str(sha))}")

    @staticmethod
    def _facts(entry: PortEntry) -> list[str]:
        lines: list[str] = []
        cats = entry.categories
        if LISTENING in cats:
            if len(entry.addresses) > 1:
                if len(entry.addresses) > 3:
                    lines.append(_plain(f"Listening on {len(entry.addresses)} local addresses (IPv4 and IPv6)"))
                else:
                    lines.append(_plain(f"Listening on {', '.join(entry.addresses)} (IPv4 and IPv6)"))
            else:
                lines.append(_fact(cats[LISTENING], "listening socket" if cats[LISTENING] == 1 else "listening sockets"))
        if ESTABLISHED in cats:
            lines.append(_fact(cats[ESTABLISHED], "established connection" if cats[ESTABLISHED] == 1 else "established connections"))
        if UDP_CATEGORY in cats:
            lines.append(_fact(cats[UDP_CATEGORY], "UDP socket" if cats[UDP_CATEGORY] == 1 else "UDP sockets"))
        other_states = [c.state for c in entry.connections if c.category == OTHER_TCP]
        if other_states:
            counts = Counter(other_states)
            waiting = sum(n for state, n in counts.items() if state in _WAIT_STATES)
            opening = sum(n for state, n in counts.items() if state in _OPENING_STATES)
            if waiting:
                lines.append(_fact(waiting, "connection waiting to close" if waiting == 1 else "connections waiting to close"))
            if opening:
                lines.append(_fact(opening, "connection opening" if opening == 1 else "connections opening"))
            remaining = len(other_states) - waiting - opening
            if remaining:
                lines.append(_fact(remaining, "connection in another state" if remaining == 1 else "connections in other states"))

        if entry.remote_summary:
            top = ", ".join(f"{ip}:{port} ({count})" for ip, port, count in entry.remote_summary[:3])
            lines.append(
                f"·  {entry.unique_remote_addresses} unique remote address"
                f'{"es" if entry.unique_remote_addresses != 1 else ""} — top: {top}'
            )
        if entry.other_ports:
            lines.append(_fact(entry.other_ports, "other port used by this process"
                               if entry.other_ports == 1 else "other ports used by this process"))
        lines.append(_plain("Per-port byte counts: Not available"))
        if entry.first_seen:
            lines.append(_plain(f"First seen by port2process: {format_timestamp(entry.first_seen)}"))
            lines.append(_plain(f"Last seen by port2process: {format_timestamp(entry.last_seen)}"))
        return lines[:6]

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.entry is not None:
            self.clicked.emit(self.entry)
        super().mousePressEvent(event)


class OpenPortsPage(QWidget):
    open_port = Signal(object)
    open_process = Signal(object)

    def __init__(self, main_window) -> None:
        super().__init__()
        self.main_window = main_window
        self.snapshot: Snapshot | None = None
        self.cards: dict[tuple, PortCard] = {}
        self.sections: dict[str, SectionLabel] = {}
        self.group_by = "port"
        self.protocol = "all"
        self.state = "all"
        self.sort_by = "port"
        self.process_filter: tuple[int, int] | None = None
        self.search_text = ""
        self._build()
        self._apply_empty()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(34, 6, 34, 0)
        root.setSpacing(0)

        title = QLabel("Open ports")
        title.setFont(bold(30))
        title.setStyleSheet(f"color: {INK};")
        root.addWidget(title)
        subtitle = QLabel("Every port this machine has open, with the process that owns it.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {MUTED};")
        root.addSpacing(3)
        root.addWidget(subtitle)
        root.addSpacing(16)

        strip_caption = QLabel("All open ports — click a port to jump to it")
        strip_caption.setFont(semibold(10))
        strip_caption.setStyleSheet(f"color: {FAINT};")
        root.addWidget(strip_caption)
        root.addSpacing(6)
        self.port_strip = PortStrip()
        self.port_strip.port_clicked.connect(self._focus_port)
        root.addWidget(self.port_strip)
        root.addSpacing(18)

        controls = QHBoxLayout()
        controls.setSpacing(16)
        self.search = SearchField("Search port, app, PID, address…", 360)
        self.search.textChanged.connect(self._on_search)
        controls.addWidget(self.search)

        group_label = QLabel("Group")
        group_label.setFont(semibold(10))
        group_label.setStyleSheet(f"color: {FAINT};")
        controls.addWidget(group_label)
        self.group_pills = PillGroup([("port", "By port"), ("process", "By process")], self.group_by)
        self.group_pills.changed.connect(self._set_group)
        controls.addWidget(self.group_pills)
        sort_label = QLabel("Sort")
        sort_label.setFont(semibold(10))
        sort_label.setStyleSheet(f"color: {FAINT};")
        controls.addWidget(sort_label)
        self.sort_pills = PillGroup(
            [("port", "Port"), ("process", "Process"), ("count", "Connections"), ("protocol", "Protocol")],
            self.sort_by,
        )
        self.sort_pills.changed.connect(self._on_sort)
        controls.addWidget(self.sort_pills)
        controls.addStretch(1)
        root.addLayout(controls)
        root.addSpacing(12)

        filters = QHBoxLayout()
        filters.setSpacing(14)
        self.protocol_pills = PillGroup([("all", "All"), ("TCP", "TCP"), ("UDP", "UDP")], self.protocol)
        self.protocol_pills.changed.connect(self._set_protocol)
        self.state_pills = PillGroup(
            [("all", "All states"), ("listening", "Listening"), ("established", "Established"),
             ("other", "Other TCP"), ("udp", "UDP")],
            self.state,
        )
        self.state_pills.changed.connect(self._set_state)
        filters.addWidget(self.protocol_pills)
        filters.addWidget(self.state_pills)
        filters.addStretch(1)

        self.process_combo = QComboBox()
        self.process_combo.setFixedWidth(210)
        self.process_combo.setStyleSheet(
            f"QComboBox {{ background: {SURFACE}; border: 0; border-radius: 12px; padding: 7px 12px; font-size: 11px; }}"
            f"QComboBox:hover {{ background: {SURFACE_HOVER}; }}"
        )
        self.process_combo.currentIndexChanged.connect(self._on_process_filter)
        filters.addWidget(self.process_combo)

        root.addLayout(filters)
        root.addSpacing(10)

        self.count_label = QLabel("")
        self.count_label.setFont(semibold(11))
        self.count_label.setStyleSheet(f"color: {FAINT};")
        root.addWidget(self.count_label)
        root.addSpacing(2)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.cards_layout = QVBoxLayout(self.container)
        self.cards_layout.setContentsMargins(2, 8, 16, 28)
        self.cards_layout.setSpacing(12)
        self.cards_layout.addStretch(1)
        self.scroll.setWidget(self.container)
        root.addWidget(self.scroll)

        self.empty = EmptyState(
            "Nothing to show here",
            "No open ports match these filters. Try another protocol, state, or search term.",
        )
        self.empty.setVisible(False)
        root.addWidget(self.empty)

    # --------------------------------------------------------------- handlers
    def _focus_port(self, protocol: str, port: int) -> None:
        target = None
        for card in self.cards.values():
            entry = card.entry
            if entry and entry.protocol == protocol and entry.local_port == port:
                target = card
                break
        if target is None:
            return
        if target.isHidden():
            self.protocol = "all"
            self.state = "all"
            self.search_text = ""
            self.process_filter = None
            self.protocol_pills.set_current("all")
            self.state_pills.set_current("all")
            self.search.edit.clear()
            self.process_combo.setCurrentIndex(0)
            self._apply_filters()
        QTimer.singleShot(0, lambda: self._reveal_card(target))

    def _reveal_card(self, card: PortCard) -> None:
        self.scroll.ensureWidgetVisible(card, 0, 20)
        for protocol, port in self.port_strip.buttons:
            button = self.port_strip.buttons[(protocol, port)]
            active = "true" if (card.entry and card.entry.protocol == protocol
                                and card.entry.local_port == port) else "false"
            if button.property("active") != active:
                button.setProperty("active", active)
                button.style().unpolish(button)
                button.style().polish(button)
        card.setProperty("focused", "true")
        card.style().unpolish(card)
        card.style().polish(card)
        QTimer.singleShot(1500, lambda: self._unfocus_card(card))

    @staticmethod
    def _unfocus_card(card: PortCard) -> None:
        try:
            card.setProperty("focused", "false")
            card.style().unpolish(card)
            card.style().polish(card)
        except RuntimeError:
            pass  # the card was replaced by a newer observation

    def _on_search(self, _text: str) -> None:
        self.search_text = self.search.text.lower()
        self._apply_filters()

    def _set_group(self, key: str) -> None:
        self.group_by = key
        self._apply_filters()

    def _set_protocol(self, key: str) -> None:
        self.protocol = key
        self._apply_filters()

    def _set_state(self, key: str) -> None:
        self.state = key
        self._apply_filters()

    def _on_sort(self, key: str) -> None:
        self.sort_by = key
        self._apply_filters()

    def _on_process_filter(self, index: int) -> None:
        data = self.process_combo.itemData(index)
        self.process_filter = tuple(data) if isinstance(data, (list, tuple)) else None
        self._apply_filters()

    # ------------------------------------------------------------------- data
    def set_snapshot(self, snapshot: Snapshot) -> None:
        self.snapshot = snapshot
        keys: set[tuple] = set()
        for entry in snapshot.port_entries:
            key = (entry.endpoint, entry.pid, entry.create_time_us)
            keys.add(key)
            card = self.cards.get(key)
            if card is None:
                card = PortCard()
                card.clicked.connect(self.open_port.emit)
                self.cards[key] = card
            card.update_entry(entry, snapshot)

        for key in set(self.cards) - keys:
            card = self.cards.pop(key)
            self.cards_layout.removeWidget(card)
            card.hide()
            card.setParent(None)
            card.deleteLater()

        summary: dict[tuple[str, int], list] = {}
        for entry in snapshot.port_entries:
            item = summary.setdefault((entry.protocol, entry.local_port), [set(), 0])
            item[0].update(entry.addresses)
            item[1] += 1
        ports = [
            (protocol, port, ", ".join(sorted(ips)), count)
            for (protocol, port), (ips, count) in sorted(summary.items(), key=lambda kv: (kv[0][1], kv[0][0]))
        ]
        self.port_strip.set_ports(ports)

        self._refresh_process_options()
        self._apply_filters()

    def on_verified(self, token, result: dict) -> None:
        if not token:
            return
        pid, created, path = token
        for entry in getattr(self, "_last_visible", []):
            if entry.pid == pid and entry.create_time_us == created and entry.process and entry.process.exe == path:
                entry.sha256 = result.get("sha256")
                entry.hash_status = result.get("hash_status", NOT_AVAILABLE)
                entry.signature_result = result.get("signature_result", NOT_AVAILABLE)
                entry.signature_status = result.get("signature_status", NOT_AVAILABLE)

    def _refresh_process_options(self) -> None:
        current = self.process_filter
        self.process_combo.blockSignals(True)
        self.process_combo.clear()
        self.process_combo.addItem("All processes", None)
        seen: set[tuple[int, int]] = set()
        for entry in sorted(self.snapshot.port_entries if self.snapshot else [], key=lambda e: (e.process.display_name if e.process else "", e.pid or 0)):
            if entry.process and entry.process.key not in seen:
                seen.add(entry.process.key)
                label = f"{entry.process.display_name} · PID {entry.pid}"
                self.process_combo.addItem(label, list(entry.process.key))
        if current in seen:
            for i in range(self.process_combo.count()):
                if self.process_combo.itemData(i) == list(current):
                    self.process_combo.setCurrentIndex(i)
                    break
        self.process_combo.blockSignals(False)

    def _matches(self, entry: PortEntry) -> bool:
        if self.protocol != "all" and entry.protocol != self.protocol:
            return False
        if self.state == "listening" and entry.primary_category != LISTENING:
            return False
        if self.state == "established" and entry.primary_category != ESTABLISHED:
            return False
        if self.state == "other" and entry.primary_category != OTHER_TCP:
            return False
        if self.state == "udp" and entry.protocol != "UDP":
            return False
        if self.process_filter and (entry.pid, entry.create_time_us) != self.process_filter:
            return False
        if self.search_text:
            haystack = " ".join(
                str(part) for part in (
                    entry.local_port, " ".join(entry.addresses), entry.protocol,
                    entry.process.display_name if entry.process else "",
                    entry.process.exe if entry.process and entry.process.exe else "",
                    entry.process.username if entry.process and entry.process.username else "",
                    entry.pid,
                )
            ).lower()
            if self.search_text not in haystack:
                return False
        return True

    def _sorted(self, entries: list[PortEntry]) -> list[PortEntry]:
        if self.sort_by == "process":
            return sorted(entries, key=lambda e: (e.process.display_name.lower() if e.process else "",
                                                  e.local_port, e.protocol, e.pid or 0))
        if self.sort_by == "count":
            return sorted(entries, key=lambda e: (-len(e.connections), e.local_port, e.protocol, e.pid or 0))
        if self.sort_by == "protocol":
            return sorted(entries, key=lambda e: (e.protocol, e.local_port, e.local_ip, e.pid or 0))
        return sorted(entries, key=lambda e: (e.local_port, e.protocol, e.local_ip, e.pid or 0))

    def _group_label(self, entry: PortEntry) -> str:
        if self.group_by == "process":
            return f"{entry.process.display_name if entry.process else NOT_AVAILABLE}   ·   PID {entry.pid}"
        return f"{entry.protocol}  {entry.local_port}"

    def _apply_filters(self) -> None:
        if self.snapshot is None:
            return
        visible = self._sorted([e for e in self.snapshot.port_entries if self._matches(e)])
        groups = [self._group_label(e) for e in visible]
        signature = tuple(
            ((e.endpoint, e.pid, e.create_time_us), group)
            for e, group in zip(visible, groups)
        )
        self._last_visible = visible
        self.count_label.setText(f"Showing {len(visible)} of {len(self.snapshot.port_entries)} port entries")

        if signature == getattr(self, "_layout_signature", None):
            # Nothing the user can see changed: leave the layout and the
            # scroll position completely untouched.
            return
        self._layout_signature = signature

        # Remember the card at the top of the viewport so live changes never
        # yank the user back to the beginning of the list.
        scrollbar = self.scroll.verticalScrollBar()
        position = scrollbar.value()
        anchor = self._scroll_anchor(position)

        self.container.setUpdatesEnabled(False)
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()  # stale geometry must never be painted again
                widget.setParent(self.container)
        for label in self.sections.values():
            label.setParent(None)
            label.deleteLater()
        self.sections.clear()

        last_group: str | None = None
        for entry, group in zip(visible, groups):
            if group != last_group:
                label = SectionLabel(group)
                self.sections[group] = label
                self.cards_layout.addWidget(label)
                label.show()
                last_group = group
            key = (entry.endpoint, entry.pid, entry.create_time_us)
            card = self.cards.get(key)
            if card:
                card.setParent(self.container)
                self.cards_layout.addWidget(card)
                card.show()
        self.cards_layout.addStretch(1)
        self.container.setUpdatesEnabled(True)

        self.empty.setVisible(len(visible) == 0)
        self.scroll.setVisible(len(visible) > 0)
        # Restore after Qt has actually recomputed the layout, otherwise the
        # scrollbar range is still zero and the value is clamped to the top.
        QTimer.singleShot(0, lambda: self._restore_scroll(anchor, position))

    def _scroll_anchor(self, position: int) -> tuple[tuple, int] | None:
        for key, card in self.cards.items():
            if not card.isVisible():
                continue
            geometry = card.geometry()
            if geometry.top() <= position < geometry.bottom():
                return key, position - geometry.top()
        return None

    def _restore_scroll(self, anchor: tuple[tuple, int] | None, fallback: int) -> None:
        bar = self.scroll.verticalScrollBar()
        target = fallback
        if anchor is not None:
            card = self.cards.get(anchor[0])
            if card is not None and card.isVisible():
                target = max(0, card.geometry().top() + anchor[1])
        if bar.value() != target:
            bar.setValue(target)

    def _apply_empty(self) -> None:
        if not self.snapshot:
            self.empty.setVisible(True)

    def on_shown(self) -> None:
        self.search.edit.setFocus()
