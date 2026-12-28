"""Crisp inline SVG icons rendered at device scale. No emoji, no icon font."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .theme import INK

_PATHS: dict[str, str] = {
    "ports": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="3.5" r="1.4"/><circle cx="12" cy="20.5" r="1.4"/><circle cx="3.5" cy="12" r="1.4"/><circle cx="20.5" cy="12" r="1.4"/><path d="M12 5v4m0 6v4M5 12h4m6 0h4"/>',
    "connections": '<circle cx="5" cy="12" r="2"/><circle cx="19" cy="12" r="2"/><path d="M7.5 12h9m-3-3 3 3-3 3"/>',
    "process": '<rect x="9" y="2.5" width="6" height="5" rx="1.4"/><rect x="2.5" y="16.5" width="6" height="5" rx="1.4"/><rect x="15.5" y="16.5" width="6" height="5" rx="1.4"/><path d="M12 7.5v5m-6.5 4v-4h13v4"/>',
    "history": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.2l3.4 2"/>',
    "settings": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v2.2m0 14.6v2.2M4.9 4.9l1.6 1.6m11 11 1.6 1.6M2.5 12h2.2m14.6 0h2.2M4.9 19.1l1.6-1.6m11-11 1.6-1.6"/>',
    "back": '<path d="M19 12H5.5m5.5-6.5L4.5 12 11 18.5"/>',
    "search": '<circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4.2 4.2"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2.4"/><path d="M16 8V5.5A2.5 2.5 0 0 0 13.5 3H5.5A2.5 2.5 0 0 0 3 5.5v8A2.5 2.5 0 0 0 5.5 16H8"/>',
    "folder": '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5h3.2l2 2.4h7.8A2.5 2.5 0 0 1 21 9.9v8.6a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 18.5z"/>',
    "chevron": '<path d="m9 5.5 6.5 6.5L9 18.5"/>',
    "chevronDown": '<path d="m5.5 9 6.5 6.5L18.5 9"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "minimize": '<path d="M5 12h14"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "restore": '<path d="M8 8V5.5A2.5 2.5 0 0 1 10.5 3H18a2.5 2.5 0 0 1 2.5 2.5V14a2.5 2.5 0 0 1-2.5 2.5H15.5M5.5 8h10A2.5 2.5 0 0 1 18 10.5v8A2.5 2.5 0 0 1 15.5 21h-10A2.5 2.5 0 0 1 3 18.5v-10A2.5 2.5 0 0 1 5.5 8z"/>',
    "export": '<path d="M12 3v11m-4-7 4-4 4 4M4 15v3.5A2.5 2.5 0 0 0 6.5 21h11a2.5 2.5 0 0 0 2.5-2.5V15"/>',
    "refresh": '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 5v6h-6"/>',
    "filter": '<path d="M3 6h18M6 12h12m-9 6h6"/>',
    "arrowUp": '<path d="M12 20V4m-6 6 6-6 6 6"/>',
    "tree": '<rect x="9" y="2.5" width="6" height="5" rx="1.4"/><path d="M12 7.5V12m0 0H5v5m7-5h7v5"/><rect x="2.5" y="17" width="5" height="4.5" rx="1.2"/><rect x="16.5" y="17" width="5" height="4.5" rx="1.2"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 1.8"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.6v.1"/>',
    "external": '<path d="M13 4h7v7m0-7-9 9"/><path d="M20 14v4a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h4"/>',
    "dot": '<circle cx="12" cy="12" r="6"/>',
}


def _svg(name: str, color: str, width: float = 1.7) -> bytes:
    path = _PATHS.get(name, _PATHS["dot"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
        f'fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
        f'stroke-linejoin="round">{path}</svg>'
    ).encode("utf-8")


@lru_cache(maxsize=256)
def icon(name: str, color: str = INK, size: int = 20, width: float = 1.7) -> QIcon:
    renderer = QSvgRenderer(_svg(name, color, width))
    pixmap = QPixmap(QSize(size * 2, size * 2))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    result = QIcon(pixmap)
    result.setIsMask(False)
    return result


def colored_pixmap(name: str, color: str, size: int) -> QPixmap:
    renderer = QSvgRenderer(_svg(name, color))
    pixmap = QPixmap(QSize(size, size))
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap
