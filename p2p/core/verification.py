"""Background hash + signature verification with path/size/mtime caching."""

from __future__ import annotations

import os
import queue
import threading
from typing import Any

from PySide6.QtCore import QThread, Signal

from .signature import cache_key, verify_file


class VerificationWorker(QThread):
    """Never blocks the UI. Results are cached by path + size + modified time."""

    result_ready = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._queue: queue.Queue = queue.Queue()
        self._cache: dict[tuple, dict[str, Any]] = {}
        self._active: set[tuple] = set()
        self._guard = threading.Lock()
        self._stop = threading.Event()
        self.setPriority(QThread.Priority.LowPriority)

    def enqueue(self, path: str, token: Any = None) -> None:
        if not path:
            return
        try:
            stat = os.stat(path)
            key = cache_key(path, stat.st_size, stat.st_mtime_ns)
        except (OSError, ValueError):
            key = (path, -1, -1)
        with self._guard:
            cached = self._cache.get(key)
            if cached is not None:
                self.result_ready.emit({**cached, "token": token})
                return
            if key in self._active:
                return
            self._active.add(key)
        self._queue.put((key, path, token))

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                key, path, token = self._queue.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                result = verify_file(path)
            except Exception:  # verification must never crash the worker
                result = {
                    "path": path,
                    "size": -1,
                    "modified_ns": -1,
                    "sha256": None,
                    "hash_status": "Not available",
                    "signature_result": "Verification failed",
                    "signature_status": "Verification failed",
                }
            with self._guard:
                self._cache[key] = result
                self._active.discard(key)
            self.result_ready.emit({**result, "token": token})
            # Spread verification over time so a burst of new executables
            # cannot saturate disk/CPU and make the whole machine feel stuck.
            self._stop.wait(0.05)

    def stop(self) -> None:
        if self._stop.is_set():
            return
        self._stop.set()
        if self.isRunning():
            self.wait(2000)
