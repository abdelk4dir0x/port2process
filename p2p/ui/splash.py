"""Splash screen driven by real startup steps (no fake delay)."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QGraphicsOpacityEffect, QLabel, QVBoxLayout, QWidget

from .theme import ACCENT, FAINT, INK, LOGO, SURFACE, bold, regular, semibold


class ThinBar(QWidget):
    """A single restrained 3px progress line."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._value = 0.0
        self.setFixedSize(320, 4)

    def getValue(self) -> float:
        return self._value

    def setValue(self, value: float) -> None:
        self._value = max(0.0, min(1.0, float(value)))
        self.update()

    value = Property(float, getValue, setValue)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = QRectF(0, 1, self.width(), 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(SURFACE))
        painter.drawRoundedRect(track, 1, 1)
        if self._value > 0:
            painter.setBrush(QColor(ACCENT))
            painter.drawRoundedRect(QRectF(0, 1, self.width() * self._value, 2), 1, 1)
        painter.end()


class Splash(QWidget):
    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        self.setFixedSize(560, 420)
        self.setStyleSheet("background: #FFFFFF;")

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(0)

        pixmap = QPixmap(str(LOGO)).scaled(
            190, 190, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.logo = QLabel()
        self.logo.setPixmap(pixmap)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_effect = QGraphicsOpacityEffect(self.logo)
        self.logo.setGraphicsEffect(self.logo_effect)
        layout.addWidget(self.logo, 0, Qt.AlignmentFlag.AlignCenter)

        title = QLabel("port2process")
        title.setFont(bold(23))
        title.setStyleSheet(f"color: {INK};")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(6)
        layout.addWidget(title)

        subtitle = QLabel("Open ports, clearly explained.")
        subtitle.setFont(regular(12))
        subtitle.setStyleSheet(f"color: {FAINT};")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(2)
        layout.addWidget(subtitle)

        layout.addSpacing(34)
        self.bar = ThinBar()
        layout.addWidget(self.bar, 0, Qt.AlignmentFlag.AlignCenter)

        self.status = QLabel("Opening history…")
        self.status.setFont(semibold(12))
        self.status.setStyleSheet(f"color: {INK};")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(16)
        layout.addWidget(self.status)

        logo_fade = QPropertyAnimation(self.logo_effect, b"opacity", self)
        logo_fade.setStartValue(0.0)
        logo_fade.setEndValue(1.0)
        logo_fade.setDuration(420)
        logo_fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        logo_fade.start()

    def set_step(self, text: str, progress: float) -> None:
        self.status.setText(text)
        animation = QPropertyAnimation(self.bar, b"value", self)
        animation.setStartValue(self.bar.value)
        animation.setEndValue(progress)
        animation.setDuration(260)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start()
        self.repaint()
