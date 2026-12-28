"""Process tree, PID reuse, process death, and permission failures."""

from __future__ import annotations

import socket
from collections import namedtuple

import psutil
from psutil import AccessDenied, NoSuchProcess

from p2p.core.availability import ACCESS_DENIED, NOT_AVAILABLE
from p2p.core.enumeration import ProcessInfoProvider, link_parents
from p2p.core.models import Connection, PortEntry, ProcessSnapshot, Snapshot, categorize
from p2p.core.enumeration import descendants

Addr = namedtuple("Addr", "ip port")
SConn = namedtuple("SConn", "fd family type laddr raddr status pid")


def _proc(pid: int, parent: int | None, created: int, name: str) -> ProcessSnapshot:
    return ProcessSnapshot(pid=pid, create_time_us=created, name=name, parent_pid=parent)


def test_descendants_only_follow_real_parent_child_data():
    root = _proc(100, None, 1, "root.exe")
    child = _proc(200, 100, 2, "child.exe")
    grandchild = _proc(300, 200, 3, "grandchild.exe")
    unrelated = _proc(400, 999, 4, "unrelated.exe")
    snapshot = Snapshot(
        timestamp=10.0,
        processes={p.key: p for p in (root, child, grandchild, unrelated)},
        by_pid={p.pid: p for p in (root, child, grandchild, unrelated)},
    )
    found = list(descendants(snapshot, 100))
    assert {p.pid for p in found} == {200, 300}
    assert 400 not in {p.pid for p in found}


def test_link_parents_attaches_parent_instance_not_just_pid():
    parent = _proc(100, None, 111, "parent.exe")
    child = _proc(200, 100, 222, "child.exe")
    by_pid = {100: parent, 200: child}
    link_parents({100: parent, 200: child}, by_pid)
    assert child.parent_create_time_us == 111


def test_pid_reuse_creates_a_new_instance(monkeypatch):
    class FakeProcess:
        start_value = 100.0

        def __init__(self, pid):
            self.pid = pid

        def create_time(self):
            return self.start_value

        def name(self):
            return "first.exe"

        def exe(self):
            return r"C:\first.exe"

        def cmdline(self):
            return ["first.exe"]

        def username(self):
            return "user"

        def ppid(self):
            return 1

    monkeypatch.setattr("p2p.core.enumeration.psutil.Process", lambda pid: FakeProcess(pid))
    provider = ProcessInfoProvider()
    first = provider.get(123)
    assert first.create_time_us == 100_000_000
    FakeProcess.start_value = 200.0  # same PID, different process instance
    second = provider.get(123)
    assert second.create_time_us == 200_000_000
    assert first is not second


def test_process_dies_mid_enumeration_is_handled(monkeypatch):
    def raise_gone(pid):
        raise NoSuchProcess(pid)

    monkeypatch.setattr("p2p.core.enumeration.psutil.Process", raise_gone)
    assert ProcessInfoProvider().get(999) is None


def test_access_denied_is_recorded_not_guessed(monkeypatch):
    class DeniedProcess:
        def create_time(self):
            return 123.0

        def name(self):
            raise AccessDenied()

        def exe(self):
            raise AccessDenied()

        def cmdline(self):
            raise AccessDenied()

        def username(self):
            raise AccessDenied()

        def ppid(self):
            raise AccessDenied()

    monkeypatch.setattr("p2p.core.enumeration.psutil.Process", lambda pid: DeniedProcess())
    snap = ProcessInfoProvider().get(7)
    assert snap.exe_status == ACCESS_DENIED
    assert snap.cmdline_status == ACCESS_DENIED
    assert snap.user_status == ACCESS_DENIED
    assert snap.parent_status == ACCESS_DENIED
    assert snap.exe is None
    assert snap.name == NOT_AVAILABLE


def test_socket_table_denial_returns_explicit_status(monkeypatch):
    def deny(kind="all"):
        raise AccessDenied()

    monkeypatch.setattr("p2p.core.enumeration.psutil.net_connections", deny)
    from p2p.core.enumeration import enumerate_connections

    conns, warnings = enumerate_connections()
    assert conns == []
    assert any("access denied" in w.lower() for w in warnings)


def test_mixed_ipv4_ipv6_and_states_are_separated():
    assert categorize("TCP", "LISTEN") == "LISTENING"
    assert categorize("TCP", "ESTABLISHED") == "ESTABLISHED"
    assert categorize("TCP", "SYN_SENT") == "OTHER_TCP"
    assert categorize("UDP", "NONE") == "UDP"
    conn = Connection("TCP", "::", 443, "2001:db8::1", 5222, "ESTABLISHED", 8, 99, "IPv6")
    assert conn.family == "IPv6"
    assert conn.remote_address == "2001:db8::1:5222"
