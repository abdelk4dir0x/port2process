"""Real socket enumeration and process attribution.

No guessing: if the OS does not give us a PID, or a process attribute cannot
be read, the field carries an explicit availability status.
"""

from __future__ import annotations

import socket
import time
from typing import Callable, Iterable, Optional

import psutil
from psutil import AccessDenied, NoSuchProcess, ZombieProcess

from .availability import ACCESS_DENIED, NOT_AVAILABLE
from .models import (
    LISTENING,
    Connection,
    PortEntry,
    ProcessSnapshot,
    Snapshot,
)


def create_time_us(process: psutil.Process) -> int:
    """Process start time in microseconds — part of the instance identity."""
    return int(round(float(process.create_time()) * 1_000_000))


def _family_label(family) -> str:
    if family == socket.AF_INET6:
        return "IPv6"
    if family == socket.AF_INET:
        return "IPv4"
    return NOT_AVAILABLE


def _protocol_label(sock_type) -> str:
    if sock_type == socket.SOCK_DGRAM:
        return "UDP"
    return "TCP"


def _safe_attr(fn, fallback: str):
    """Return (value, status). Distinguishes denied/missing from real values."""
    try:
        value = fn()
    except AccessDenied:
        return None, ACCESS_DENIED
    except (NoSuchProcess, ZombieProcess):
        return None, NOT_AVAILABLE
    except (OSError, RuntimeError, ValueError):
        return None, NOT_AVAILABLE
    return value, "Available"


class ProcessInfoProvider:
    """Caches attributes by (PID, creation time) so PID reuse cannot leak data."""

    def __init__(self) -> None:
        self._cache: dict[int, tuple[int, ProcessSnapshot]] = {}

    def get(self, pid: int) -> Optional[ProcessSnapshot]:
        try:
            proc = psutil.Process(pid)
            started = create_time_us(proc)
        except (NoSuchProcess, ZombieProcess):
            # process exited between enumeration and lookup
            cached = self._cache.get(pid)
            if cached:
                snap = cached[1]
                snap.gone = True
                return snap
            return None
        except AccessDenied:
            cached = self._cache.get(pid)
            if cached:
                return cached[1]
            return ProcessSnapshot(
                pid=pid,
                create_time_us=-1,  # explicit sentinel, never a fabricated start time
                name=NOT_AVAILABLE,
                exe_status=ACCESS_DENIED,
                cmdline_status=ACCESS_DENIED,
                user_status=ACCESS_DENIED,
                parent_status=ACCESS_DENIED,
                start_status=ACCESS_DENIED,
            )
        except (OSError, RuntimeError, ValueError):
            return None

        cached = self._cache.get(pid)
        if cached is not None and cached[0] == started:
            snap = cached[1]
            snap.gone = False
            return snap

        name, name_status = _safe_attr(proc.name, NOT_AVAILABLE)
        exe, exe_status = _safe_attr(proc.exe, NOT_AVAILABLE)
        cmd, cmd_status = _safe_attr(proc.cmdline, NOT_AVAILABLE)
        user, user_status = _safe_attr(proc.username, NOT_AVAILABLE)
        ppid, parent_status = _safe_attr(proc.ppid, NOT_AVAILABLE)

        snap = ProcessSnapshot(
            pid=pid,
            create_time_us=started,
            name=name or NOT_AVAILABLE,
            exe=exe if exe_status == "Available" else None,
            cmdline=list(cmd) if cmd_status == "Available" and cmd else None,
            cmdline_status=cmd_status,
            username=user if user_status == "Available" else None,
            user_status=user_status,
            parent_pid=ppid if parent_status == "Available" else None,
            parent_status=parent_status,
            exe_status=exe_status,
            start_status="Available",
        )
        self._cache[pid] = (started, snap)
        return snap

    def forget(self, pid: int) -> None:
        self._cache.pop(pid, None)


def enumerate_connections() -> tuple[list[Connection], list[str]]:
    """Read the OS socket tables. Returns (connections, warnings)."""
    warnings: list[str] = []
    try:
        raw = psutil.net_connections(kind="all")
    except AccessDenied:
        return [], ["Socket table access denied. Run as administrator for full attribution."]
    except (OSError, RuntimeError, NotImplementedError) as exc:
        return [], [f"Socket enumeration unavailable: {type(exc).__name__}"]

    connections: list[Connection] = []
    seen: set[tuple] = set()
    unowned = 0
    for conn in raw:
        protocol = _protocol_label(conn.type)
        if protocol not in ("TCP", "UDP"):
            continue
        laddr = conn.laddr
        raddr = conn.raddr
        if not laddr:
            continue
        local_ip = str(laddr.ip) if getattr(laddr, "ip", None) is not None else NOT_AVAILABLE
        local_port = int(getattr(laddr, "port", 0) or 0)
        remote_ip = str(raddr.ip) if raddr and getattr(raddr, "ip", None) is not None else None
        remote_port = int(raddr.port) if raddr and getattr(raddr, "port", None) is not None else None
        state = str(conn.status or "")
        key = (
            protocol,
            local_ip,
            local_port,
            remote_ip,
            remote_port,
            state,
            conn.pid,
            str(conn.family),
        )
        if key in seen:
            continue
        seen.add(key)
        if conn.pid is None:
            unowned += 1
        connections.append(
            Connection(
                protocol=protocol,
                local_ip=local_ip,
                local_port=local_port,
                remote_ip=remote_ip,
                remote_port=remote_port,
                state=state,
                pid=conn.pid,
                create_time_us=None,
                family=_family_label(conn.family),
            )
        )
    if unowned:
        warnings.append(
            f"{unowned} socket{'s' if unowned != 1 else ''} had no owning PID in the OS table."
        )
    return connections, warnings


def link_parents(processes: dict[tuple[int, int], ProcessSnapshot], by_pid: dict[int, ProcessSnapshot]) -> None:
    """Attach the parent's creation time when the parent instance is present."""
    for snap in processes.values():
        if snap.parent_pid is None:
            continue
        parent = by_pid.get(snap.parent_pid)
        if parent is not None:
            snap.parent_create_time_us = parent.create_time_us


def build_snapshot(
    provider: ProcessInfoProvider | None = None,
    history_lookup: Optional[Callable[[str, tuple], tuple[Optional[float], Optional[float]]]] = None,
) -> Snapshot:
    """One full refresh. Safe to call from a worker thread."""
    started = time.time()
    provider = provider or ProcessInfoProvider()
    connections, warnings = enumerate_connections()

    socket_pids = {c.pid for c in connections if c.pid is not None}
    try:
        all_pids = list(psutil.pids())
    except (OSError, RuntimeError):
        all_pids = []
        warnings.append("Process list unavailable for this refresh.")
    pids = sorted(socket_pids | set(all_pids))

    processes: dict[tuple[int, int], ProcessSnapshot] = {}
    by_pid: dict[int, ProcessSnapshot] = {}
    for pid in pids:
        snap = provider.get(pid)
        if snap is None:
            continue
        by_pid[pid] = snap
        processes[snap.key] = snap
    link_parents(processes, by_pid)

    for conn in connections:
        if conn.pid is not None and conn.pid in by_pid:
            conn.create_time_us = by_pid[conn.pid].create_time_us

    # Group per local endpoint per process instance. Multiple processes on one
    # port therefore produce separate entries with their own PIDs/addresses.
    grouped: dict[tuple, PortEntry] = {}
    for conn in connections:
        # Protocol + port + process instance. IPv4 and IPv6 sockets on the
        # same port belong to one service and must not be shown as two apps.
        key = (conn.protocol, conn.local_port, conn.pid, conn.create_time_us)
        entry = grouped.get(key)
        if entry is None:
            entry = PortEntry(
                protocol=conn.protocol,
                local_ip=conn.local_ip,
                local_port=conn.local_port,
                pid=conn.pid,
                create_time_us=conn.create_time_us,
                process=by_pid.get(conn.pid) if conn.pid is not None else None,
                local_ips=[conn.local_ip],
            )
            grouped[key] = entry
        elif conn.local_ip not in entry.local_ips:
            entry.local_ips.append(conn.local_ip)
        entry.connections.append(conn)

    # Per-process portfolio counts (used for "also listening on N other ports").
    endpoints_by_process: dict[tuple[int, int], set[tuple[str, str, int]]] = {}
    listening_by_process: dict[tuple[int, int], set[tuple[str, str, int]]] = {}
    for entry in grouped.values():
        if entry.pid is None or entry.create_time_us is None:
            continue
        key = (entry.pid, entry.create_time_us)
        endpoints_by_process.setdefault(key, set()).add(entry.endpoint)
        if LISTENING in entry.categories:
            listening_by_process.setdefault(key, set()).add(entry.endpoint)
    for entry in grouped.values():
        if entry.pid is None or entry.create_time_us is None:
            continue
        key = (entry.pid, entry.create_time_us)
        entry.other_ports = max(0, len(endpoints_by_process.get(key, ())) - 1)
        entry.other_listen_ports = max(0, len(listening_by_process.get(key, ())) - 1)

    # Attach stored first/last seen; these cover monitoring periods only.
    if history_lookup is not None:
        for entry in grouped.values():
            try:
                first, last = history_lookup("port", (entry.protocol, ",".join(entry.addresses), entry.local_port, entry.pid, entry.create_time_us))
            except Exception:  # history must never break a refresh
                first, last = None, None
            entry.first_seen, entry.last_seen = first, last

    entries = sorted(
        grouped.values(),
        key=lambda e: (e.local_port, e.protocol, e.local_ip, e.pid or -1),
    )

    parented = {p.parent_pid for p in processes.values() if p.parent_pid is not None}
    roots = [p.pid for p in processes.values() if p.pid not in parented]

    return Snapshot(
        timestamp=started,
        connections=connections,
        processes=processes,
        by_pid=by_pid,
        port_entries=entries,
        roots=sorted(roots),
        warnings=warnings,
        duration=time.time() - started,
    )


def connections_for_process(snapshot: Snapshot, key: tuple[int, int]) -> list[Connection]:
    return [c for c in snapshot.connections if (c.pid, c.create_time_us) == key]


def descendants(snapshot: Snapshot, root_pid: int) -> Iterable[ProcessSnapshot]:
    """Breadth-first descendants using real parent/child relationships."""
    queue = [root_pid]
    visited = {root_pid}
    while queue:
        pid = queue.pop(0)
        for proc in snapshot.processes.values():
            if proc.parent_pid == pid and proc.pid not in visited:
                visited.add(proc.pid)
                yield proc
                queue.append(proc.pid)
