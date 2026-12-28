"""Phase 1 core tests: real enumeration, attribution, grouping, history."""

from __future__ import annotations

import hashlib
import socket
import tempfile
from collections import namedtuple
from pathlib import Path

import psutil

from p2p.core.availability import (
    ACCESS_DENIED,
    AVAILABLE,
    NOT_AVAILABLE,
    NOT_CHECKED,
    VERIFICATION_FAILED,
    format_count,
    present,
)
from p2p.core.enumeration import ProcessInfoProvider, build_snapshot, enumerate_connections
from p2p.core.history import HistoryStore
from p2p.core.signature import cache_key, sha256_file
from p2p.core.models import ESTABLISHED, LISTENING, UDP_CATEGORY, categorize

Addr = namedtuple("Addr", "ip port")
SConn = namedtuple("SConn", "fd family type laddr raddr status pid")


def test_availability_vocabulary():
    assert present(None) == NOT_AVAILABLE
    assert present("") == NOT_AVAILABLE
    assert present([]) == NOT_AVAILABLE
    assert present(0) == 0
    assert present("real") == "real"
    assert present(None, unavailable=ACCESS_DENIED) == ACCESS_DENIED
    assert format_count(4, "connection") == "4 connections"
    assert format_count(1, "connection") == "1 connection"
    source = Path(__file__).resolve().parents[1] / "p2p" / "core" / "availability.py"
    text = source.read_text(encoding="utf-8")
    for verdict in ("suspicious", "malicious", "safe", "threat score", "risk score"):
        assert verdict not in text.lower()


def test_categorization_keeps_states_distinct():
    assert categorize("TCP", "LISTEN") == LISTENING
    assert categorize("TCP", "ESTABLISHED") == ESTABLISHED
    assert categorize("TCP", "TIME_WAIT") == "OTHER_TCP"
    assert categorize("UDP", "NONE") == UDP_CATEGORY


def test_real_socket_enumeration_and_attribution():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(4)
    test_port = listener.getsockname()[1]
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp_port = udp.getsockname()[1]
    client = socket.create_connection(("127.0.0.1", test_port))
    accepted, _ = listener.accept()
    try:
        connections, warnings = enumerate_connections()
        assert any(c.local_port == test_port and c.state == "LISTEN" for c in connections)
        assert any(c.local_port == test_port and c.state == "ESTABLISHED" for c in connections)
        assert any(c.local_port == udp_port and c.protocol == "UDP" for c in connections)
        assert isinstance(warnings, list)

        snapshot = build_snapshot(ProcessInfoProvider())
        tcp_entry = snapshot.entry_for("TCP", "127.0.0.1", test_port)
        udp_entry = snapshot.entry_for("UDP", "127.0.0.1", udp_port)
        assert tcp_entry is not None and udp_entry is not None
        assert tcp_entry.pid == psutil.Process().pid
        assert tcp_entry.process is not None
        assert tcp_entry.process.exe and tcp_entry.process.exe.lower().endswith(".exe")
        assert tcp_entry.process.username not in (None, "", NOT_AVAILABLE)
        assert LISTENING in tcp_entry.categories and ESTABLISHED in tcp_entry.categories
        assert udp_entry.categories.get(UDP_CATEGORY, 0) >= 1
        assert all(c.create_time_us is not None for c in tcp_entry.connections)
    finally:
        for sock in (client, accepted, listener, udp):
            sock.close()


def test_multiple_processes_on_one_port_are_separate_entries(monkeypatch):
    """Synthetic socket table: two PIDs share one port -> two entries."""
    own = psutil.Process().pid
    fake = [
        SConn(1, socket.AF_INET, socket.SOCK_STREAM, Addr("127.0.0.1", 45001), Addr("1.2.3.4", 443), "ESTABLISHED", own),
        SConn(2, socket.AF_INET, socket.SOCK_STREAM, Addr("127.0.0.1", 45001), Addr("5.6.7.8", 80), "ESTABLISHED", own),
        SConn(3, socket.AF_INET, socket.SOCK_STREAM, Addr("127.0.0.1", 45001), Addr("9.9.9.9", 53), "ESTABLISHED", 4),
    ]
    monkeypatch.setattr("p2p.core.enumeration.psutil.net_connections", lambda kind="all": fake)
    monkeypatch.setattr("p2p.core.enumeration.psutil.pids", lambda: [own, 4])
    snapshot = build_snapshot(ProcessInfoProvider())
    entries = [e for e in snapshot.port_entries if e.local_port == 45001]
    assert len(entries) == 2  # one entry per owning process instance
    own_entry = next(e for e in entries if e.pid == own)
    assert len(own_entry.connections) == 2
    assert own_entry.unique_remote_addresses == 2
    assert [ip for ip, port, count in own_entry.remote_summary][:2] == ["1.2.3.4", "5.6.7.8"]
    assert all(e.pid in (own, 4) for e in entries)


def test_ipv4_and_ipv6_on_same_port_merge_into_one_entry(monkeypatch):
    """One service listening on 0.0.0.0 and :: is one port entry, not two apps."""
    own = psutil.Process().pid
    fake = [
        SConn(1, socket.AF_INET, socket.SOCK_STREAM, Addr("0.0.0.0", 443), Addr(None, 0), "LISTEN", own),
        SConn(2, socket.AF_INET6, socket.SOCK_STREAM, Addr("::", 443), Addr(None, 0), "LISTEN", own),
    ]
    monkeypatch.setattr("p2p.core.enumeration.psutil.net_connections", lambda kind="all": fake)
    monkeypatch.setattr("p2p.core.enumeration.psutil.pids", lambda: [own])
    snapshot = build_snapshot(ProcessInfoProvider())
    matches = [e for e in snapshot.port_entries if e.local_port == 443]
    assert len(matches) == 1
    assert set(matches[0].addresses) == {"0.0.0.0", "::"}
    assert len(matches[0].connections) == 2
    assert matches[0].endpoint == ("TCP", 443)


def test_history_persistence_and_pid_reuse(tmp_path: Path):
    db = tmp_path / "history.sqlite3"
    store = HistoryStore(db)
    store.start_session()
    key = ("TCP", "127.0.0.1", 12345, 4242, 111)
    store.record_snapshot(_snapshot_with_port(key, at=100.0))
    store.record_snapshot(_snapshot_with_port(key, at=110.0))
    first, last = store.first_last("port", key)
    assert (first, last) == (100.0, 110.0)

    # Same PID, different creation time -> a different instance, never merged.
    reuse = ("TCP", "127.0.0.1", 12345, 4242, 222)
    store.record_snapshot(_snapshot_with_port(reuse, at=120.0))
    assert store.first_last("port", reuse)[0] == 120.0
    assert store.first_last("port", key)[1] == 110.0
    events = store.query("event", search="first_seen")
    assert len(events) >= 2
    store.close()

    reopened = HistoryStore(db)
    assert reopened.first_last("port", key) == (100.0, 110.0)
    assert reopened.first_last("port", reuse) == (120.0, 120.0)
    reopened.close()


def test_sha256_and_cache_key(tmp_path: Path):
    payload = b"port2process facts only"
    target = tmp_path / "sample.bin"
    target.write_bytes(payload)
    digest, status = sha256_file(str(target))
    assert digest == hashlib.sha256(payload).hexdigest()
    assert status == AVAILABLE
    stat = target.stat()
    assert cache_key(str(target), stat.st_size, stat.st_mtime_ns)[1:] == (stat.st_size, stat.st_mtime_ns)
    missing, missing_status = sha256_file(str(tmp_path / "nope.bin"))
    assert missing is None and missing_status == NOT_AVAILABLE
    assert NOT_CHECKED != VERIFICATION_FAILED


def _snapshot_with_port(key, at: float):
    from p2p.core.models import Connection, PortEntry, ProcessSnapshot, Snapshot

    protocol, ip, port, pid, created = key
    proc = ProcessSnapshot(pid=pid, create_time_us=created, name="test.exe")
    conn = Connection(protocol, ip, port, None, None, "LISTEN", pid, created, "IPv4")
    entry = PortEntry(protocol, ip, port, pid, created, proc, [conn])
    return Snapshot(timestamp=at, connections=[conn], processes={proc.key: proc},
                    by_pid={pid: proc}, port_entries=[entry])
