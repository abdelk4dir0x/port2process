"""Process tree with soft indentation guides instead of hard lines."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QAbstractItemView, QTreeWidget, QTreeWidgetItem

from .theme import INK, MUTED, semibold


class SoftTreeWidget(QTreeWidget):
    def __init__(self, columns: tuple[str, ...] = ("Process", "PID"), widths: list[int] | None = None) -> None:
        super().__init__()
        self.setColumnCount(len(columns))
        self.setHeaderLabels(list(columns))
        self.setIndentation(20)
        self.setLineWidth(0)
        self.setRootIsDecorated(True)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setStyleSheet(
            f"""
            QTreeWidget {{ background: transparent; border: 0; font-size: 11px; color: {INK}; }}
            QTreeWidget::item {{ padding: 6px 4px; border: 0; }}
            QTreeWidget::item:alternate {{ background: #FAFAFC; }}
            QTreeWidget::item:selected {{ background: #EEF0FF; color: {INK}; }}
            QHeaderView::section {{ background: transparent; color: {MUTED}; border: 0;
                padding: 0 8px; font-size: 10px; font-weight: 600; }}
            """
        )
        self.header().setFixedHeight(30)
        for index, width in enumerate(widths or [380, 80]):
            self.setColumnWidth(index, width)

    def drawBranches(self, painter: QPainter, rect, index) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(224, 224, 232), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        depth = 0
        parent = index.parent()
        while parent.isValid():
            depth += 1
            parent = parent.parent()
        x = rect.left() + self.indentation() * depth + self.indentation() // 2
        mid = rect.center().y()
        path = QPainterPath()
        path.moveTo(x, rect.top())
        path.lineTo(x, mid)
        path.lineTo(x + 9, mid)
        painter.drawPath(path)
        painter.restore()


class ProcessNode(QTreeWidgetItem):
    def __init__(self, process, label: str) -> None:
        super().__init__([label, str(process.pid)])
        self.process_key = (process.pid, process.create_time_us)
        self.setFont(0, semibold(11))
