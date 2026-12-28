"""Headless UI tests: filtering, grouping, sorting and navigation state."""

from __future__ import annotations

import pytest

from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QSizePolicy

from p2p.core.enumeration import ProcessInfoProvider, build_snapshot
from p2p.core.history import HistoryStore
from p2p.core.models import Connection, PortEntry, ProcessSnapshot, Snapshot
from p2p.core.monitor import StartupResult
from p2p.ui.main_window import MainWindow
from p2p.ui.pages.open_ports import OpenPortsPage


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _snapshot():
    a = ProcessSnapshot(pid=100, create_time_us=111, name="alpha.exe", exe=r"C:\alpha.exe", username="u")
    b = ProcessSnapshot(pid=200, create_time_us=222, name="beta.exe", exe=r"C:\beta.exe", username="u")
    entries = [
        PortEntry("TCP", "127.0.0.1", 80, 100, 111, a,
                  [Connection("TCP", "127.0.0.1", 80, None, None, "LISTEN", 100, 111, "IPv4")]),
        PortEntry("TCP", "127.0.0.1", 443, 100, 111, a,
                  [Connection("TCP", "127.0.0.1", 443, "1.2.3.4", 5555, "ESTABLISHED", 100, 111, "IPv4")]),
        PortEntry("UDP", "0.0.0.0", 5353, 200, 222, b,
                  [Connection("UDP", "0.0.0.0", 5353, None, None, "NONE", 200, 222, "IPv4")]),
    ]
    return Snapshot(timestamp=1000.0, processes={a.key: a, b.key: b},
                    by_pid={100: a, 200: b}, port_entries=entries)


def test_filters_grouping_and_sorting(app):
    page = OpenPortsPage(object())
    page.set_snapshot(_snapshot())
    assert len(page._last_visible) == 3

    page._set_protocol("UDP")
    assert [e.local_port for e in page._last_visible] == [5353]
    assert all(card.isHidden() or key[0][0] == "UDP" for key, card in page.cards.items())

    page._set_protocol("all")
    page._set_state("listening")
    assert [e.local_port for e in page._last_visible] == [80]
    page._set_state("established")
    assert [e.local_port for e in page._last_visible] == [443]

    page._set_state("all")
    page.search.edit.setText("alpha")
    assert {e.local_port for e in page._last_visible} == {80, 443}
    page.search.edit.setText("5353")
    assert [e.local_port for e in page._last_visible] == [5353]

    page.search.edit.clear()
    page._set_group("process")
    assert len(page.sections) == 2  # two owning processes
    page.sort_pills.buttons["count"].click()
    assert len(page._last_visible) == 3
    assert page.sort_pills.buttons["count"].isChecked()
    assert page.sort_pills.buttons["count"].property("active") == "true"


def _hosted_page(app, page):
    host = QMainWindow()
    host.setCentralWidget(page)
    host.resize(1200, 800)
    host.show()
    app.processEvents()
    return host


def test_filtered_cards_survive_repeated_refreshes(app):
    page = OpenPortsPage(object())
    host = _hosted_page(app, page)
    page.set_snapshot(_snapshot())
    page.process_filter = (100, 111)
    page._apply_filters()
    assert len(page._last_visible) == 2
    for _ in range(3):
        page.set_snapshot(page.snapshot)
        app.processEvents()
    cards = [page.cards_layout.itemAt(i).widget() for i in range(page.cards_layout.count())]
    shown = [c for c in cards if c is not None and hasattr(c, "entry")]
    assert len(shown) == 2
    assert all(c.isVisible() for c in shown)
    assert not page.empty.isVisible()
    host.close()


def test_live_add_does_not_jump_scroll_to_top(app):
    page = OpenPortsPage(object())
    host = _hosted_page(app, page)
    snap = _snapshot()
    for port in range(100, 140):
        proc = ProcessSnapshot(pid=300 + port, create_time_us=1000 + port,
                               name=f"p{port}.exe", exe=rf"C:\p{port}.exe", username="u")
        snap.port_entries.append(PortEntry(
            "TCP", "127.0.0.1", port, proc.pid, proc.create_time_us, proc,
            [Connection("TCP", "127.0.0.1", port, None, None, "LISTEN", proc.pid, proc.create_time_us, "IPv4")],
        ))
        snap.processes[proc.key] = proc
        snap.by_pid[proc.pid] = proc
    page.set_snapshot(snap)
    app.processEvents()
    bar = page.scroll.verticalScrollBar()
    bar.setValue(120)
    app.processEvents()
    before = bar.value()
    assert before > 0

    proc = ProcessSnapshot(pid=300, create_time_us=333, name="early.exe", exe=r"C:\early.exe", username="u")
    new_entry = PortEntry("TCP", "127.0.0.1", 1, 300, 333, proc,
                          [Connection("TCP", "127.0.0.1", 1, None, None, "LISTEN", 300, 333, "IPv4")])
    snap.port_entries.insert(0, new_entry)
    snap.processes[proc.key] = proc
    snap.by_pid[300] = proc
    page.set_snapshot(snap)
    app.processEvents()
    QTest.qWait(30)
    app.processEvents()
    assert bar.value() >= before - 40  # anchored to the same content, not the top
    host.close()


def test_single_instance_guard(app):
    from p2p.app import InstanceGuard

    key = "p2p-test-single-instance"
    first = InstanceGuard(key)
    second = InstanceGuard(key)
    try:
        assert first.is_secondary is False
        assert second.is_secondary is True
    finally:
        first.shutdown()


def test_port_summary_strip_lists_ports_and_emits_click(app):
    page = OpenPortsPage(object())
    host = _hosted_page(app, page)
    page.set_snapshot(_snapshot())
    strip = page.port_strip
    assert set(strip.buttons) == {("TCP", 80), ("TCP", 443), ("UDP", 5353)}
    assert all(button.isVisible() for button in strip.buttons.values())
    received = []
    strip.port_clicked.connect(lambda protocol, port: received.append((protocol, port)))
    strip.buttons[("UDP", 5353)].click()
    assert received == [("UDP", 5353)]
    host.close()


def test_live_tables_are_scrollable(app, tmp_path):
    provider = ProcessInfoProvider()
    history = HistoryStore(tmp_path / "scroll.sqlite3")
    result = StartupResult.__new__(StartupResult)
    result.settings = __import__("p2p.core.settings", fromlist=["Settings"]).Settings(tmp_path / "scroll.json")
    result.history = history
    result.provider = provider
    result.snapshot = build_snapshot(provider, history.first_last)
    window = MainWindow(result)
    try:
        for name in ("connections", "history"):
            table = window.pages[name].table
            assert table.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Expanding
            assert table.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAsNeeded
        investigation = window.pages["port"]
        assert investigation.socket_table.sizePolicy().verticalPolicy() == QSizePolicy.Policy.Fixed
    finally:
        window.shutdown()


def test_navigation_back_preserves_landing_filters(app, tmp_path):
    provider = ProcessInfoProvider()
    history = HistoryStore(tmp_path / "ui_test.sqlite3")
    result = StartupResult.__new__(StartupResult)
    result.settings = __import__("p2p.core.settings", fromlist=["Settings"]).Settings(tmp_path / "ui.json")
    result.history = history
    result.provider = provider
    result.snapshot = build_snapshot(provider, history.first_last)
    window = MainWindow(result)
    try:
        page = window.pages["ports"]
        page._set_protocol("UDP")
        entry = next((e for e in result.snapshot.port_entries if e.protocol == "UDP"), None)
        if entry:
            window.open_port(entry)
            assert window.current_page == "port"
            window.go_back()
            assert window.current_page == "ports"
            assert page.protocol == "UDP"
    finally:
        window.shutdown()
