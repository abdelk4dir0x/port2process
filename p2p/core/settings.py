"""Small JSON settings store. No services, no persistence mechanisms."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "refresh_interval": 2.0,
    "export_folder": "",
    "group_by": "port",
    "show_loopback": True,
    "font_scale": 1.0,
}


def default_settings_path() -> Path:
    root = os.environ.get("APPDATA") or os.path.expanduser("~")
    folder = Path(root) / "port2process"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "settings.json"


class Settings:
    def __init__(self, path: os.PathLike | str | None = None) -> None:
        self.path = Path(path) if path else default_settings_path()
        self._lock = threading.RLock()
        self._data = dict(DEFAULTS)
        self.load()

    def load(self) -> None:
        try:
            if self.path.exists():
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data.update(loaded)
        except (OSError, ValueError, TypeError):
            pass
        self._data["refresh_interval"] = self._coerce_interval(self._data.get("refresh_interval"))

    @staticmethod
    def _coerce_interval(value: Any) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return float(DEFAULTS["refresh_interval"])
        return min(60.0, max(0.5, number))

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            if key == "refresh_interval":
                self._data[key] = self._coerce_interval(value)
            self.save()

    def update(self, values: dict[str, Any]) -> None:
        with self._lock:
            self._data.update(values)
            self.save()

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError:
            pass

    def as_dict(self) -> dict[str, Any]:
        with self._lock:
            return dict(self._data)
