"""Reusable airy controls: pills, search field, section labels, empty states."""

from __future__ import annotations

from typing import Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .icons import icon
from .theme import FAINT, INK, MUTED, bold, regular, semibold


class PillGroup(QWidget):
    """A row of rounded, mutually-exclusive filter pills."""

    changed = Signal(str)

    def __init__(self, options: Iterable[tuple[str, str]], current: str | None = None) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        options = list(options)
        for key, label in options:
            button = QPushButton(label)
            button.setObjectName("pill")
            button.setCheckable(True)
            button.setFont(semibold(11))
            button.clicked.connect(lambda _=False, k=key: self._clicked(k))
            self.group.addButton(button)
            layout.addWidget(button)
            self.buttons[key] = button
        selected = current if current in self.buttons else (options[0][0] if options else None)
        if selected:
            self.set_current(selected)

    def _clicked(self, key: str) -> None:
        # Update the visible selected state (black pill) on every click.
        self.set_current(key)
        self.changed.emit(key)

    def set_current(self, key: str) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)
            for name, button in self.buttons.items():
                button.setProperty("active", "true" if name == key else "false")
                button.style().unpolish(button)
                button.style().polish(button)

    @property
    def current(self) -> str | None:
        checked = self.group.checkedButton()
        return next((k for k, b in self.buttons.items() if b is checked), None)


class SearchField(QWidget):
    """Large minimal rounded search with an inline icon."""

    def __init__(self, placeholder: str = "Search", width: int = 380) -> None:
        super().__init__()
        self.setFixedWidth(width)
        self.edit = QLineEdit()
        self.edit.setObjectName("searchField")
        self.edit.setPlaceholderText(placeholder)
        self.edit.setFixedHeight(44)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.edit)
        self.glass = QLabel(self.edit)
        self.glass.setPixmap(icon("search", FAINT, 18).pixmap(18, 18))
        self.glass.move(15, 13)
        self.glass.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.edit.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    @property
    def text(self) -> str:
        return self.edit.text().strip()

    @property
    def textChanged(self):
        return self.edit.textChanged

    def clear(self) -> None:
        self.edit.clear()


class SectionLabel(QLabel):
    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setFont(semibold(11))
        self.setStyleSheet(f"color: {FAINT}; padding: 10px 4px 2px 4px;")


class EmptyState(QWidget):
    """Calm, friendly zero-results state. No red, no alarms."""

    def __init__(self, title: str, detail: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setFont(bold(18))
        label.setStyleSheet(f"color: {INK};")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel(detail)
        sub.setFont(regular(12))
        sub.setStyleSheet(f"color: {MUTED};")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setWordWrap(True)
        layout.addStretch(1)
        layout.addWidget(label)
        layout.addWidget(sub)
        layout.addStretch(1)


def elide(text: str, font: QFontLike, width: int) -> str:  # noqa: F821
    metrics = QFontMetrics(font)
    return metrics.elidedText(text or "", Qt.TextElideMode.ElideRight, max(1, width))
