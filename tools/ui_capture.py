"""Headless UI screenshot for visual verification (offscreen Qt)."""
import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PYTHONUTF8"] = "1"

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from p2p.core.enumeration import ProcessInfoProvider, build_snapshot
from p2p.core.history import HistoryStore
from p2p.core.monitor import StartupResult
from p2p.core.settings import Settings
from p2p.ui.main_window import MainWindow
from p2p.ui.theme import GLOBAL_STYLE, apply_palette

app = QApplication([])
apply_palette(app)
app.setStyleSheet(GLOBAL_STYLE)
hist = HistoryStore(ROOT / "capture_history.sqlite3")
provider = ProcessInfoProvider()
snap = build_snapshot(provider, hist.first_last)
result = StartupResult(Settings(ROOT / "capture_settings.json"), hist, provider, snap)
window = MainWindow(result)
window.showNormal()  # leave offscreen platform's tiny fullscreen geometry
window.resize(1600, 1000)


def capture():
    if "--settings" in sys.argv:
        window.navigate("settings", history=False)
        app.processEvents()
        target = ROOT / "ui_settings.png"
    elif "--history" in sys.argv:
        window.navigate("history", history=False)
        app.processEvents()
        target = ROOT / "ui_history.png"
    elif "--connections" in sys.argv:
        window.navigate("connections", history=False)
        app.processEvents()
        target = ROOT / "ui_connections.png"
    elif "--processes" in sys.argv:
        window.navigate("processes", history=False)
        app.processEvents()
        target = ROOT / "ui_processes.png"
    elif "--investigation" in sys.argv:
        entry = next((e for e in snap.port_entries if e.local_port in (135, 139) and e.pid), None)
        if entry is None:
            entry = next((e for e in snap.port_entries if e.pid), None)
        window.on_snapshot(snap)
        window.open_port(entry)
        app.processEvents()
        if "--bottom" in sys.argv:
            page = window.pages["port"]
            page.scroll.verticalScrollBar().setValue(2000)
            app.processEvents()
            target = ROOT / "ui_investigation_bottom.png"
        else:
            target = ROOT / "ui_investigation.png"
    else:
        target = ROOT / "ui_capture.png"
    window.grab().save(str(target))
    print("saved", target, target.stat().st_size)
    window.shutdown()
    app.quit()


QTimer.singleShot(1500, capture)
app.exec()
