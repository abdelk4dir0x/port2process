"""Real on-disk file metadata. Every field is measured or explicitly unavailable."""

from __future__ import annotations

import os
import sys
from typing import Optional

from .availability import ACCESS_DENIED, NOT_AVAILABLE

_SIZE_UNITS = ("B", "KB", "MB", "GB")


def human_size(size: int | None) -> str:
    if size is None or size < 0:
        return NOT_AVAILABLE
    value = float(size)
    unit = 0
    while value >= 1024 and unit < len(_SIZE_UNITS) - 1:
        value /= 1024
        unit += 1
    if unit == 0:
        return f"{int(value)} B"
    return f"{value:.1f} {_SIZE_UNITS[unit]}"


def file_size(path: str | None) -> tuple[int | None, str]:
    if not path:
        return None, NOT_AVAILABLE
    try:
        return os.stat(path).st_size, "Available"
    except FileNotFoundError:
        return None, NOT_AVAILABLE
    except (OSError, PermissionError, ValueError):
        return None, ACCESS_DENIED


def version_info(path: str | None) -> dict[str, str]:
    """Version/publisher metadata from the PE resources, if readable."""
    result = {key: NOT_AVAILABLE for key in (
        "FileVersion", "ProductVersion", "CompanyName", "ProductName", "FileDescription"
    )}
    if not path or sys.platform != "win32":
        return result
    try:
        import win32api

        info = win32api.GetFileVersionInfo(path, "\\")
        translations = info.get("VarFileInfo", {}).get("Translation", [])
        lang, codepage = (translations[0] if translations else (0x0409, 0x04B0))
        block = f"\\StringFileInfo\\{lang:04X}{codepage:04X}\\"
        for key in result:
            try:
                value = win32api.GetFileVersionInfo(path, block + key)
                if value:
                    result[key] = str(value)
            except Exception:
                pass
    except Exception:
        return result
    return result
