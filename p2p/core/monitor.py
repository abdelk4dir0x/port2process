"""Live monitoring thread and real startup steps for the splash screen."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional

from PySide6.QtCore import QThread, Signal

from .enumeration import ProcessInfoProvider, build_snapshot
from .history import HistoryStore
from .models import Snapshot
from .settings import Settings


@dataclass
class StartupResult:
    settings: Settings
    history: HistoryStore
    provider: ProcessInfoProvider
    snapshot: Snapshot


class StartupWorker(QThread):
    """Performs actual startup work and reports the real step it is on."""

    step = Signal(str)
    ready = Signal(object)
    failed = Signal(str)

    def run(self) -> None:
        self.setPriority(QThread.Priority.LowPriority)
        try:
            self.step.emit("Opening history…")
            settings = Settings()
            history = HistoryStore()

            self.step.emit("Reading ports…")
            provider = ProcessInfoProvider()
            snapshot = build_snapshot(provider, history.first_last)

            self.step.emit("Starting monitor…")
            history.start_session()
            history.record_snapshot(snapshot)

            self.ready.emit(StartupResult(settings, history, provider, snapshot))
        except Exception as exc:  # pragma: no cover - startup failure path
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class Monitor(QThread):
    """Refreshes on an interval; emits snapshots on the requesting thread."""

    snapshot_ready = Signal(object)
    status = Signal(str)
    error = Signal(str)

    def __init__(
        self,
        history: HistoryStore,
        provider: ProcessInfoProvider,
        interval: float = 2.0,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.history = history
        self.provider = provider
        self.interval = float(interval)
        self._stop = __import__("threading").Event()
        self._force = __import__("threading").Event()
        self._paused = False

    def set_interval(self, seconds: float) -> None:
        self.interval = max(0.5, min(60.0, float(seconds)))

    def request_refresh(self) -> None:
        """Ask the running loop for an immediate refresh (no extra thread)."""
        self._force.set()

    def pause(self, paused: bool) -> None:
        self._paused = paused

    def stop(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        if self.isRunning():
            self.wait(3000)

    def _wait(self) -> None:
        if self._force.is_set():
            self._force.clear()
            return
        deadline = time.monotonic() + self.interval
        while not self._stop.is_set() and time.monotonic() < deadline:
            if self._paused:
                deadline = time.monotonic() + self.interval
            self._stop.wait(0.05)

    def run(self) -> None:
        self.setPriority(QThread.Priority.LowPriority)
        self.status.emit("Monitoring")
        while not self._stop.is_set():
            started = time.time()
            try:
                snap = build_snapshot(self.provider, self.history.first_last)
                self.history.record_snapshot(snap)
                self.snapshot_ready.emit(snap)
            except Exception as exc:  # keep monitoring alive on transient errors
                self.error.emit(f"Refresh interrupted: {type(exc).__name__}: {exc}")
            elapsed = time.time() - started
            self._wait()
