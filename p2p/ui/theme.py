"""Premium white, bold, airy design system."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QGraphicsDropShadowEffect

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
LOGO = ASSETS / "logo.png"
APP_ICON = ASSETS / "app.ico"

# Restrained palette: white, near-black, one accent used sparingly.
WHITE = "#FFFFFF"
INK = "#141418"
INK_SOFT = "#3A3A42"
MUTED = "#71717A"
FAINT = "#A1A1AA"
SURFACE = "#F6F6F8"
SURFACE_HOVER = "#F1F1F5"
ACCENT = "#4F46E5"
ACCENT_TINT = "#EEF0FF"
ACCENT_SOFT = "#DCDFFF"
SUCCESS_TINT = "#F1F5F2"  # factual "available" tint, never a verdict
WARN_TINT = "#F7F7F8"

SHADOW_COLOR = QColor(20, 20, 28, 16)
SHADOW_STRONG = QColor(20, 20, 28, 30)

FONT_FILES = (
    "Inter-Regular.ttf",
    "Inter-Medium.ttf",
    "Inter-SemiBold.ttf",
    "Inter-Bold.ttf",
    "Inter-ExtraBold.ttf",
)

_loaded = False


def load_fonts() -> str:
    """Register bundled fonts. Returns the family name to use."""
    global _loaded
    if not _loaded:
        for name in FONT_FILES:
            path = ASSETS / name
            if path.exists():
                QFontDatabase.addApplicationFont(str(path))
        _loaded = True
    families = [f for f in QFontDatabase.families() if f == "Inter"]
    return families[0] if families else "Segoe UI"


FONT_FAMILY = None  # set by load_fonts via font()


def font(size: int, weight: int = QFont.Weight.Normal) -> QFont:
    result = QFont(load_fonts(), size)
    result.setWeight(weight)
    if weight >= QFont.Weight.Bold:
        result.setBold(True)
    return result


def bold(size: int) -> QFont:
    return font(size, QFont.Weight.Bold)


def semibold(size: int) -> QFont:
    return font(size, QFont.Weight.DemiBold)


def medium(size: int) -> QFont:
    return font(size, QFont.Weight.Medium)


def regular(size: int) -> QFont:
    return font(size, QFont.Weight.Normal)


def apply_shadow(widget, blur: int = 18, offset_y: int = 3, strong: bool = False) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0, offset_y)
    effect.setColor(SHADOW_STRONG if strong else SHADOW_COLOR)
    widget.setGraphicsEffect(effect)


def apply_palette(app) -> None:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(WHITE))
    palette.setColor(QPalette.ColorRole.Base, QColor(WHITE))
    palette.setColor(QPalette.ColorRole.Text, QColor(INK))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(INK))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(FAINT))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT_TINT))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(INK))
    app.setPalette(palette)


GLOBAL_STYLE = f"""
* {{ font-family: 'Inter', 'Segoe UI', sans-serif; }}
QWidget {{ background: {WHITE}; color: {INK}; }}
QToolTip {{ background: {INK}; color: white; padding: 6px 9px; border-radius: 8px; font-size: 12px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #DDDDE3; border-radius: 5px; min-height: 40px; }}
QScrollBar::handle:vertical:hover {{ background: #C9C9D1; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #DDDDE3; border-radius: 5px; min-width: 40px; }}
QLineEdit#searchField {{
    background: {SURFACE};
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 10px 14px 10px 42px;
    font-size: 13px;
    color: {INK};
}}
QLineEdit#searchField:focus {{ background: {WHITE}; border: 1px solid {ACCENT_SOFT}; }}
QPushButton#pill {{
    background: {SURFACE};
    color: {INK_SOFT};
    border: 0;
    border-radius: 14px;
    padding: 8px 15px;
    font-size: 12px;
}}
QPushButton#pill:hover {{ background: {SURFACE_HOVER}; }}
QPushButton#pill[active="true"] {{ background: {INK}; color: {WHITE}; }}
QPushButton#ghost {{
    background: transparent; color: {INK_SOFT}; border: 0;
    border-radius: 10px; padding: 8px 12px; font-size: 12px;
}}
QPushButton#ghost:hover {{ background: {SURFACE}; }}
QPushButton#primary {{
    background: {ACCENT}; color: white; border: 0;
    border-radius: 12px; padding: 10px 18px; font-size: 12px;
}}
QPushButton#primary:hover {{ background: #4338CA; }}
QPushButton#windowControl {{ background: transparent; border: 0; border-radius: 8px; }}
QPushButton#windowControl:hover {{ background: #EDEDF1; }}
QPushButton#windowControlClose:hover {{ background: #FDECEC; }}
QPushButton#portChip {{
    background: #F4F4F7; color: {INK}; border: 0;
    border-radius: 11px; padding: 6px 11px; font-size: 11px;
}}
QPushButton#portChip:hover {{ background: #E9E9F0; }}
QPushButton#portChip[active="true"] {{ background: {INK}; color: {WHITE}; }}
"""
