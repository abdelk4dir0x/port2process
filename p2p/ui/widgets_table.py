"""Clean, borderless tables used across investigation pages."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QSizePolicy, QTableWidget, QTableWidgetItem

from .theme import INK, MUTED, SURFACE, semibold, regular


class FactsTable(QTableWidget):
    def __init__(self, columns: list[str], widths: list[int] | None = None,
                 fixed_height: bool = False) -> None:
        super().__init__(0, len(columns))
        self._fixed_height = fixed_height
        self.setHorizontalHeaderLabels(columns)
        self.verticalHeader().setVisible(False)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed if fixed_height else QSizePolicy.Policy.Expanding,
        )
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._batch = False
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setFixedHeight(32)
        header.setStyleSheet(
            f"QHeaderView::section {{ background: transparent; color: {MUTED}; "
            f"border: 0; padding: 0 8px; font-size: 10px; font-weight: 600; }}"
        )
        self.setStyleSheet(
            f"""
            QTableWidget {{ background: transparent; border: 0; font-size: 11px; color: {INK}; }}
            QTableWidget::item {{ padding: 7px 8px; border: 0; }}
            QTableWidget::item:alternate {{ background: #FAFAFC; }}
            QTableWidget::item:selected {{ background: #EEF0FF; color: {INK}; }}
            """
        )
        if widths:
            for index, width in enumerate(widths):
                self.setColumnWidth(index, width)

    def add_row(self, values: list[str], data: object = None) -> int:
        row = self.rowCount()
        self.insertRow(row)
        for column, value in enumerate(values):
            item = QTableWidgetItem(str(value) if value is not None else "")
            item.setFont(regular(11))
            if data is not None:
                item.setData(Qt.ItemDataRole.UserRole, data)
            self.setItem(row, column, item)
        self._resize_height()
        return row

    def clear_rows(self) -> None:
        self.setRowCount(0)
        self._resize_height()

    def begin_batch(self) -> None:
        self._batch = True
        self.setUpdatesEnabled(False)

    def end_batch(self) -> None:
        self._batch = False
        self._resize_height()
        self.setUpdatesEnabled(True)

    def _resize_height(self) -> None:
        if self._batch or not self._fixed_height:
            return
        height = 34 + self.rowCount() * 32
        self.setMinimumHeight(height)
        self.setMaximumHeight(height)
