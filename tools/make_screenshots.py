"""Generate documentation screenshots from synthetic data (no real host data).

Run:  py tools/make_screenshots.py
Outputs: docs/screenshots/open-ports.png, docs/screenshots/port-investigation.png
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["PYTHONUTF8"] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication

from p2p.core.enumeration import ProcessInfoProvider
from p2p.core.history import HistoryStore
from p2p.core.models import Connection, PortEntry, ProcessSnapshot, Snapshot
from p2p.core.monitor import StartupResult
from p2p.core.settings import Settings
import p2p.ui.main_window as main_window
from p2p.ui.theme import GLOBAL_STYLE, apply_palette

OUT = ROOT / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)


def _process(pid, name, path, parent):
    return ProcessSnapshot(
        pid=pid, create_time_us=1767000000000000 + pid * 1000,
        name=name, exe=path, cmdline=[name, "--service"],
        username="EXAMPLE-PC\\demo", parent_pid=parent,
    )


def build_demo_snapshot():
    web = _process(4242, "sample-web.exe", r"C:\Program Files\Sample\samples\sample-web.exe", 900)
    dns = _process(4310, "sample-dns.exe", r"C:\Windows\System32\sample-dns.exe", 900)
    parent = _process(900, "sample-host.exe", r"C:\Windows\System32\sample-host.exe", 4)
    entries = [
        PortEntry("TCP", "0.0.0.0", 443, web.pid, web.create_time_us, web,
                  [Connection("TCP", "0.0.0.0", 443, None, None, "LISTEN", web.pid, web.create_time_us, "IPv4"),
                   Connection("TCP", "::", 443, None, None, "LISTEN", web.pid, web.create_time_us, "IPv6"),
                   Connection("TCP", "0.0.0.0", 443, "203.0.113.10", 52244, "ESTABLISHED", web.pid, web.create_time_us, "IPv4")],
                  local_ips=["0.0.0.0", "::"]),
        PortEntry("TCP", "0.0.0.0", 80, web.pid, web.create_time_us, web,
                  [Connection("TCP", "0.0.0.0", 80, None, None, "LISTEN", web.pid, web.create_time_us, "IPv4")]),
        PortEntry("UDP", "0.0.0.0", 53, dns.pid, dns.create_time_us, dns,
                  [Connection("UDP", "0.0.0.0", 53, None, None, "NONE", dns.pid, dns.create_time_us, "IPv4"),
                   Connection("UDP", "::", 53, None, None, "NONE", dns.pid, dns.create_time_us, "IPv6")],
                  local_ips=["0.0.0.0", "::"]),
    ]
    processes = {p.key: p for p in (web, dns, parent)}
    by_pid = {p.pid: p for p in (web, dns, parent)}
    for e in entries:
        e.first_seen = 1767000000.0
        e.last_seen = 1767000100.0
    return Snapshot(timestamp=1767000100.0, connections=[c for e in entries for c in e.connections],
                    processes=processes, by_pid=by_pid, port_entries=entries)


def main() -> None:
    app = QApplication([])
    apply_palette(app)
    app.setStyleSheet(GLOBAL_STYLE)
    main_window.is_admin = lambda: True  # clean documentation screenshot

    with tempfile.TemporaryDirectory() as tmp:
        history = HistoryStore(Path(tmp) / "history.sqlite3")
        settings = Settings(Path(tmp) / "settings.json")
        snap = build_demo_snapshot()
        result = StartupResult(settings, history, ProcessInfoProvider(), snap)
        window = main_window.MainWindow(result)
        window.showNormal()
        window.resize(1600, 1000)
        window.monitor.pause(True)
        window.verifier.stop()
        app.processEvents()
        window.monitor.pause(True)

        window.navigate("ports", history=False)
        app.processEvents()
        window.grab().save(str(OUT / "open-ports.png"))
        print("saved", OUT / "open-ports.png")

        entry = next(e for e in snap.port_entries if e.local_port == 443)
        window.open_port(entry)
        app.processEvents()
        window.grab().save(str(OUT / "port-investigation.png"))
        print("saved", OUT / "port-investigation.png")

        window.shutdown()
    app.quit()


if __name__ == "__main__":
    main()
