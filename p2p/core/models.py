"""Typed observations. Every field is measured or explicitly unavailable."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .availability import NOT_AVAILABLE

TCP = "TCP"
UDP = "UDP"

# categories used to keep listening sockets distinct from outbound ones
LISTENING = "LISTENING"
ESTABLISHED = "ESTABLISHED"
OTHER_TCP = "OTHER_TCP"
UDP_CATEGORY = "UDP"

CATEGORY_LABELS = {
    LISTENING: "Listening",
    ESTABLISHED: "Established",
    OTHER_TCP: "Other TCP states",
    UDP_CATEGORY: "UDP",
}

# psutil connection status strings mapped to a category, case-insensitively.
_PSUTIL_CATEGORY = {
    "LISTEN": LISTENING,
    "ESTABLISHED": ESTABLISHED,
    "NONE": UDP_CATEGORY,
}


def categorize(protocol: str, state: str) -> str:
    """Map a real socket state to one of the four display categories."""
    if protocol == UDP:
        return UDP_CATEGORY
    return _PSUTIL_CATEGORY.get((state or "").upper(), OTHER_TCP)


@dataclass
class Connection:
    """One socket row from the OS socket table.

    Mutable only so the owning process instance can be linked after the OS
    socket table has been read; all fields remain measured values.
    """

    protocol: str
    local_ip: str
    local_port: int
    remote_ip: Optional[str]
    remote_port: Optional[int]
    state: str
    pid: Optional[int]
    create_time_us: Optional[int]
    family: str

    @property
    def endpoint(self) -> tuple[str, str, int]:
        return (self.protocol, self.local_ip, self.local_port)

    @property
    def category(self) -> str:
        return categorize(self.protocol, self.state)

    @property
    def remote_address(self) -> str:
        if self.remote_ip is None or self.remote_port is None:
            return NOT_AVAILABLE
        return f"{self.remote_ip}:{self.remote_port}"

    @property
    def local_address(self) -> str:
        return f"{self.local_ip}:{self.local_port}"

    def as_dict(self) -> dict:
        return {
            "protocol": self.protocol,
            "family": self.family,
            "local_ip": self.local_ip,
            "local_port": self.local_port,
            "remote_ip": self.remote_ip,
            "remote_port": self.remote_port,
            "state": self.state,
            "category": self.category,
            "pid": self.pid,
            "create_time_us": self.create_time_us,
        }


@dataclass
class ProcessSnapshot:
    """A single process *instance* (PID + creation time, never PID alone)."""

    pid: int
    create_time_us: int
    name: str
    exe: Optional[str] = None
    cmdline: Optional[list[str]] = None
    username: Optional[str] = None
    parent_pid: Optional[int] = None
    parent_create_time_us: Optional[int] = None
    gone: bool = False
    # explicit per-field access outcomes, never inferred from absence
    exe_status: str = "Available"
    cmdline_status: str = "Available"
    user_status: str = "Available"
    parent_status: str = "Available"
    start_status: str = "Available"

    @property
    def key(self) -> tuple[int, int]:
        return (self.pid, self.create_time_us)

    @property
    def display_name(self) -> str:
        return self.name or f"PID {self.pid}"

    @property
    def command_line(self) -> str:
        if not self.cmdline:
            return self.cmdline_status
        return " ".join(self.cmdline)

    def as_dict(self) -> dict:
        return {
            "pid": self.pid,
            "create_time_us": self.create_time_us,
            "name": self.name,
            "exe": self.exe or self.exe_status,
            "exe_status": self.exe_status,
            "command_line": self.command_line,
            "cmdline_status": self.cmdline_status,
            "user": self.username or self.user_status,
            "user_status": self.user_status,
            "parent_pid": self.parent_pid,
            "parent_create_time_us": self.parent_create_time_us,
            "parent_status": self.parent_status,
            "gone": self.gone,
        }


@dataclass
class PortEntry:
    """One process instance's presence on one port/protocol.

    All local addresses (IPv4 + IPv6) for that port are merged into a single
    entry; they are listed in ``local_ips`` so nothing is hidden.
    """

    protocol: str
    local_ip: str  # primary address, kept for stable history keys
    local_port: int
    pid: Optional[int]
    create_time_us: Optional[int]
    process: Optional[ProcessSnapshot]
    connections: list[Connection] = field(default_factory=list)
    local_ips: list[str] = field(default_factory=list)
    first_seen: Optional[float] = None
    last_seen: Optional[float] = None
    other_listen_ports: int = 0
    other_ports: int = 0
    hash_status: str = "Not checked"
    signature_status: str = "Not checked"
    signature_result: str = "Not checked"
    sha256: Optional[str] = None

    @property
    def endpoint(self) -> tuple[str, int]:
        """Identity of a port entry: protocol + port, never the local IP."""
        return (self.protocol, self.local_port)

    @property
    def addresses(self) -> list[str]:
        """Every real local address, IPv4 first, in a stable order."""
        unique = dict.fromkeys(self.local_ips or [self.local_ip])
        return sorted(unique, key=lambda address: (":" in address, address))

    @property
    def state(self) -> str:
        """Primary state shown in the card header (TCP listening wins)."""
        for cat in (LISTENING, ESTABLISHED, UDP_CATEGORY, OTHER_TCP):
            if any(c.category == cat for c in self.connections):
                return self.connections[0].state if cat == UDP_CATEGORY else cat
        return NOT_AVAILABLE

    @property
    def categories(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for c in self.connections:
            counts[c.category] = counts.get(c.category, 0) + 1
        return counts

    @property
    def established(self) -> list[Connection]:
        return [c for c in self.connections if c.category == ESTABLISHED]

    @property
    def listening(self) -> list[Connection]:
        return [c for c in self.connections if c.category == LISTENING]

    @property
    def other_tcp(self) -> list[Connection]:
        return [c for c in self.connections if c.category == OTHER_TCP]

    @property
    def remote_summary(self) -> list[tuple[str, int, int]]:
        """(remote_ip, remote_port, count) sorted by count then address."""
        counts: dict[tuple[str, int], int] = {}
        for c in self.connections:
            if c.remote_ip and c.remote_port is not None:
                counts[(c.remote_ip, c.remote_port)] = counts.get((c.remote_ip, c.remote_port), 0) + 1
        ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        return [(ip, port, count) for (ip, port), count in ordered]

    @property
    def unique_remote_addresses(self) -> int:
        return len({c.remote_ip for c in self.connections if c.remote_ip})

    def as_dict(self) -> dict:
        p = self.process
        return {
            "protocol": self.protocol,
            "local_ip": self.local_ip,
            "local_ips": self.addresses,
            "local_port": self.local_port,
            "state": self.state,
            "category": self.primary_category,
            "pid": self.pid,
            "create_time_us": self.create_time_us,
            "exe": p.exe if p else NOT_AVAILABLE,
            "process_name": p.display_name if p else NOT_AVAILABLE,
            "connections": [c.as_dict() for c in self.connections],
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
            "signature_status": self.signature_status,
            "signature_result": self.signature_result,
            "hash_status": self.hash_status,
            "sha256": self.sha256 or self.hash_status,
        }

    @property
    def primary_category(self) -> str:
        for cat in (LISTENING, ESTABLISHED, UDP_CATEGORY, OTHER_TCP):
            if cat in self.categories:
                return cat
        return OTHER_TCP


@dataclass
class Snapshot:
    """A complete observation gathered in one refresh."""

    timestamp: float
    connections: list[Connection] = field(default_factory=list)
    processes: dict[tuple[int, int], ProcessSnapshot] = field(default_factory=dict)
    by_pid: dict[int, ProcessSnapshot] = field(default_factory=dict)
    port_entries: list[PortEntry] = field(default_factory=list)
    roots: list[int] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duration: float = 0.0

    def children_of(self, pid: int) -> list[ProcessSnapshot]:
        return [
            p
            for p in self.processes.values()
            if p.parent_pid == pid and (p.parent_create_time_us in (None, self.by_pid.get(pid).create_time_us if pid in self.by_pid else None))
        ]

    def entry_for(self, protocol: str, ip: str, port: int, pid: int | None = None) -> Optional[PortEntry]:
        matches = [
            e
            for e in self.port_entries
            if e.endpoint == (protocol, port) and ip in e.addresses
            and (pid is None or e.pid == pid)
        ]
        return matches[0] if matches else None
