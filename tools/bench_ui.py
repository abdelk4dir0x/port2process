"""Measure main-thread cost of applying a live snapshot to the UI."""
import os
import sys
import time
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PYTHONUTF8"] = "1"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from p2p.ui.theme import GLOBAL_STYLE

app = QApplication([])
app.setStyleSheet(GLOBAL_STYLE)
from p2p.core.enumeration import ProcessInfoProvider, build_snapshot
from p2p.core.history import HistoryStore
from p2p.core.monitor import StartupResult
from p2p.core.settings import Settings
from p2p.ui.main_window import MainWindow

provider = ProcessInfoProvider()
history = HistoryStore(ROOT / "bench_history.sqlite3")
snap = build_snapshot(provider, history.first_last)
window = MainWindow(StartupResult(Settings(ROOT / "bench_settings.json"), history, provider, snap))
window.showNormal()
window.resize(1600, 1000)
app.processEvents()
window.monitor.pause(True)
window.verifier.stop()

for page in ("ports", "connections", "processes"):
    window.navigate(page, history=False)
    window.pages[page].set_snapshot(snap)
    app.processEvents()
    timings = []
    app.processEvents()  # settle deferred scroll restores before timing
    for _ in range(8):
        started = time.perf_counter()
        window.pages[page].set_snapshot(snap)
        timings.append((time.perf_counter() - started) * 1000)
    print(f"{page:12s} avg {sum(timings)/len(timings):7.1f} ms  max {max(timings):7.1f} ms")

timings = []
app.processEvents()
for _ in range(8):
    started = time.perf_counter()
    window.on_snapshot(snap)
    timings.append((time.perf_counter() - started) * 1000)
print(f"{'all pages':12s} avg {sum(timings)/len(timings):7.1f} ms  max {max(timings):7.1f} ms")
window.shutdown()
app.quit()
