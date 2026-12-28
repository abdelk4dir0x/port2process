"""SQLite history: observations and changes, never full periodic snapshots.

Identity is always PID + creation time. A connection that disappears is not
deleted; its last_seen simply stops advancing. History covers only the periods
in which port2process was actually monitoring.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Iterable, Optional

from .models import Snapshot

SCHEMA_VERSION = 1


def _appdata_dir() -> Path:
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    return Path(root) / "port2process"


def default_db_path() -> Path:
    path = _appdata_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path / "history.sqlite3"


def _s(value: Optional[str]) -> str:
    """SQLite-safe sentinel for an unavailable remote address."""
    return "" if value is None else str(value)


def _rs(value: str) -> Optional[str]:
    return None if value == "" else value


class HistoryStore:
    """Thread-safe SQLite store. One connection per store, guarded by a lock."""

    def __init__(self, db_path: os.PathLike | str | None = None) -> None:
        self.path = Path(db_path) if db_path else default_db_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=NORMAL")
        self._create_schema()
        self._active: dict[str, set[tuple]] = {}
        self.session_id: Optional[str] = None

    def _create_schema(self) -> None:
        with self._lock, self._db:
            self._db.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS processes (
                    pid INTEGER NOT NULL,
                    create_time_us INTEGER NOT NULL,
                    name TEXT, exe TEXT, username TEXT,
                    parent_pid INTEGER,
                    parent_create_time_us INTEGER,
                    first_seen REAL NOT NULL, last_seen REAL NOT NULL,
                    PRIMARY KEY (pid, create_time_us)
                );
                CREATE TABLE IF NOT EXISTS ports (
                    protocol TEXT NOT NULL, local_ip TEXT NOT NULL,
                    local_port INTEGER NOT NULL,
                    pid INTEGER, create_time_us INTEGER,
                    first_seen REAL NOT NULL, last_seen REAL NOT NULL,
                    PRIMARY KEY (protocol, local_ip, local_port, pid, create_time_us)
                );
                CREATE TABLE IF NOT EXISTS connections (
                    protocol TEXT NOT NULL, local_ip TEXT NOT NULL,
                    local_port INTEGER NOT NULL,
                    remote_ip TEXT NOT NULL, remote_port INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    pid INTEGER, create_time_us INTEGER,
                    first_seen REAL NOT NULL, last_seen REAL NOT NULL,
                    PRIMARY KEY (protocol, local_ip, local_port, remote_ip,
                                 remote_port, state, pid, create_time_us)
                );
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL, session TEXT, kind TEXT NOT NULL,
                    subject TEXT, detail TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_ports_seen ON ports(last_seen);
                CREATE INDEX IF NOT EXISTS idx_conn_seen ON connections(last_seen);
                CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
                """
            )
            self._db.execute(
                "INSERT OR REPLACE INTO meta(key,value) VALUES ('schema_version',?)",
                (str(SCHEMA_VERSION),),
            )

    # ---------------------------------------------------------------- sessions
    def start_session(self) -> str:
        self.session_id = uuid.uuid4().hex[:12]
        self._event("monitor_start", "session", self.session_id,
                    "Monitoring started; history only covers active monitoring periods.")
        return self.session_id

    def end_session(self) -> None:
        if self.session_id:
            self._event("monitor_stop", "session", self.session_id,
                        "Monitoring stopped.")
            self.session_id = None

    def _event(self, kind: str, subject: str, detail: str = "", ts: float | None = None) -> None:
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO events(ts,session,kind,subject,detail) VALUES (?,?,?,?,?)",
                (ts if ts is not None else time.time(), self.session_id, kind, subject, detail),
            )

    # ---------------------------------------------------------------- recording
    def record_snapshot(self, snapshot: Snapshot) -> None:
        """Upsert first/last seen; log newly observed and disappeared keys."""
        now = snapshot.timestamp
        with self._lock, self._db:
            for proc in snapshot.processes.values():
                self._db.execute(
                    """INSERT INTO processes(pid,create_time_us,name,exe,username,
                           parent_pid,parent_create_time_us,first_seen,last_seen)
                       VALUES (?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(pid,create_time_us) DO UPDATE SET
                           last_seen=excluded.last_seen,
                           name=excluded.name, exe=excluded.exe,
                           username=excluded.username,
                           parent_pid=excluded.parent_pid,
                           parent_create_time_us=excluded.parent_create_time_us""",
                    (proc.pid, proc.create_time_us, proc.name, proc.exe, proc.username,
                     proc.parent_pid, proc.parent_create_time_us, now, now),
                )

            port_keys: set[tuple] = set()
            for entry in snapshot.port_entries:
                key = (entry.protocol, entry.local_ip, entry.local_port,
                       entry.pid, entry.create_time_us)
                port_keys.add(key)
                self._db.execute(
                    """INSERT INTO ports(protocol,local_ip,local_port,pid,create_time_us,
                           first_seen,last_seen) VALUES (?,?,?,?,?,?,?)
                       ON CONFLICT(protocol,local_ip,local_port,pid,create_time_us)
                       DO UPDATE SET last_seen=excluded.last_seen""",
                    (*key, now, now),
                )

            conn_rows: dict[tuple, tuple] = {}
            for c in snapshot.connections:
                key = (c.protocol, c.local_ip, c.local_port, _s(c.remote_ip),
                       -1 if c.remote_port is None else c.remote_port, c.state,
                       c.pid, c.create_time_us)
                conn_rows[key] = (c.pid, c.create_time_us)
                self._db.execute(
                    """INSERT INTO connections(protocol,local_ip,local_port,remote_ip,
                           remote_port,state,pid,create_time_us,first_seen,last_seen)
                       VALUES (?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(protocol,local_ip,local_port,remote_ip,remote_port,
                           state,pid,create_time_us)
                       DO UPDATE SET last_seen=excluded.last_seen""",
                    (*key, now, now),
                )

        # Detect first-seen / no-longer-present using in-memory sets only.
        for kind, keys in (("port", port_keys), ("connection", set(conn_rows))):
            previous = self._active.get(kind, set())
            for key in sorted(keys - previous):
                self._event("first_seen", kind, self._describe(kind, key), ts=now)
            for key in sorted(previous - keys):
                self._event("last_seen", kind, self._describe(kind, key), ts=now)
            self._active[kind] = set(keys)

    @staticmethod
    def _describe(kind: str, key: tuple) -> str:
        if kind == "port" and len(key) == 5:
            protocol, ip, port, pid, created = key
            owner = f"PID {pid}" if pid is not None else "no PID available"
            return f"{protocol} {ip}:{port} — {owner}"
        if kind == "connection" and len(key) == 8:
            protocol, ip, port, rip, rport, state, pid, created = key
            remote = f"{_rs(rip)}:{rport}" if rport != -1 else "remote not available"
            return f"{protocol} {ip}:{port} → {remote} [{state}]"
        return str(key)

    # ---------------------------------------------------------------- queries
    def first_last(self, kind: str, key: tuple) -> tuple[Optional[float], Optional[float]]:
        table = {"process": "processes", "port": "ports", "connection": "connections"}.get(kind)
        if table is None:
            return None, None
        if table == "processes" and len(key) == 2:
            where, params = "pid=? AND create_time_us=?", tuple(key)
        elif table == "ports" and len(key) == 5:
            where = "protocol=? AND local_ip=? AND local_port=? AND pid IS ? AND create_time_us IS ?"
            params = tuple(key)
        elif table == "connections" and len(key) == 8:
            where = ("protocol=? AND local_ip=? AND local_port=? AND remote_ip=? AND "
                     "remote_port=? AND state=? AND pid IS ? AND create_time_us IS ?")
            key = (key[0], key[1], key[2], _s(key[3]), key[4], key[5], key[6], key[7])
            params = key
        else:
            return None, None
        with self._lock:
            row = self._db.execute(
                f"SELECT first_seen,last_seen FROM {table} WHERE {where}", params
            ).fetchone()
        return (row[0], row[1]) if row else (None, None)

    def query(self, kind: str, *, search: str = "", limit: int = 1000) -> list[dict[str, Any]]:
        table = {"process": "processes", "port": "ports", "connection": "connections",
                 "event": "events"}.get(kind)
        if table is None:
            return []
        sql = f"SELECT * FROM {table}"
        params: list[Any] = []
        if search:
            columns = {
                "processes": ["name", "exe", "username"],
                "ports": ["protocol", "local_ip", "local_port", "pid"],
                "connections": ["protocol", "local_ip", "local_port", "remote_ip", "remote_port", "state", "pid"],
                "events": ["kind", "subject", "detail"],
            }[table]
            sql += " WHERE " + " OR ".join(f"CAST({c} AS TEXT) LIKE ?" for c in columns)
            params.extend([f"%{search}%"] * len(columns))
        sql += " ORDER BY rowid DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, params).fetchall()]

    def clear(self) -> None:
        with self._lock, self._db:
            for table in ("processes", "ports", "connections", "events"):
                self._db.execute(f"DELETE FROM {table}")
        self._active.clear()

    def close(self) -> None:
        self.end_session()
        with self._lock:
            self._db.close()
