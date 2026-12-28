"""Real file hash and WinVerifyTrust results. No safety verdicts.

The signature result is literally what WinVerifyTrust returns. "No signature
present" is a factual statement about a signature, not a judgment about a file.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import sys
from ctypes import wintypes
from typing import Any, Optional

from .availability import (
    AVAILABLE,
    NOT_AVAILABLE,
    NOT_CHECKED,
    VERIFICATION_FAILED,
)

IS_WINDOWS = sys.platform == "win32"

class _GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(text: str) -> _GUID:
    """Parse {XXXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXXX} into a native GUID."""
    cleaned = text.strip().strip("{}")
    first, second, third, fourth, fifth = cleaned.split("-")
    tail = bytes.fromhex(fourth + fifth)
    return _GUID(
        int(first, 16), int(second, 16), int(third, 16),
        (ctypes.c_ubyte * 8)(*tail),
    )


WINTRUST_ACTION_GENERIC_VERIFY_V2 = (
    _guid("{00AAC56B-CD44-11D0-8CC2-00C04FC295EE}") if IS_WINDOWS else None
)

WTD_UI_NONE = 0x00000002  # critical: never let WinVerifyTrust show a dialog
WTD_REVOKE_NONE = 0x00000000  # keeps verification offline
WTD_STATEACTION_VERIFY = 0x00000001
WTD_STATEACTION_CLOSE = 0x00000002
WTD_CACHE_ONLY_URL_RETRIEVAL = 0x00001000

TRUST_E_NOSIGNATURE = 0x800B0100
TRUST_E_NO_SIGNATURE = 0x800B0100


class _WINTRUST_FILE_INFO(ctypes.Structure):
    _fields_ = [
        ("cbStruct", wintypes.DWORD),
        ("pcwszFilePath", wintypes.LPCWSTR),
        ("hFile", wintypes.HANDLE),
        ("pgKnownSubject", ctypes.c_void_p),
    ]


class _WINTRUST_DATA(ctypes.Structure):
    """Exact WINTRUST_DATA layout from wintrust.h (64-bit: 88 bytes).

    Getting the field order wrong makes WinVerifyTrust read dwStateAction as
    dwUIChoice, which displays a popup dialog, and misreads the subject.
    """

    _fields_ = [
        ("cbStruct", wintypes.DWORD),
        ("pPolicyCallbackData", ctypes.c_void_p),
        ("pSIPClientData", ctypes.c_void_p),
        ("dwUIChoice", wintypes.DWORD),
        ("fdwRevocationChecks", wintypes.DWORD),
        ("dwUnionChoice", wintypes.DWORD),
        ("pFile", ctypes.POINTER(_WINTRUST_FILE_INFO)),  # union member
        ("dwStateAction", wintypes.DWORD),
        ("hWVTStateData", wintypes.HANDLE),
        ("pwszURLReference", wintypes.LPCWSTR),
        ("dwProvFlags", wintypes.DWORD),
        ("dwUIContext", wintypes.DWORD),
        ("pSignatureSettings", ctypes.c_void_p),
    ]


def _as_unsigned(code: int) -> int:
    return code & 0xFFFFFFFF


def sha256_file(path: str, chunk_size: int = 1024 * 1024) -> tuple[Optional[str], str]:
    """Return (hash, status). Reads in chunks; never guesses."""
    if not path:
        return None, NOT_AVAILABLE
    try:
        digest = hashlib.sha256()
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(chunk_size), b""):
                digest.update(chunk)
        return digest.hexdigest(), AVAILABLE
    except (OSError, PermissionError):
        return None, NOT_AVAILABLE


def winverifytrust(path: str) -> tuple[str, str]:
    """Return (result, status) from WinVerifyTrust. Windows only."""
    if not IS_WINDOWS:
        return NOT_AVAILABLE, NOT_AVAILABLE
    if not path or not os.path.isfile(path):
        return NOT_AVAILABLE, NOT_AVAILABLE
    try:
        wintrust = ctypes.windll.wintrust
        file_info = _WINTRUST_FILE_INFO()
        file_info.cbStruct = ctypes.sizeof(_WINTRUST_FILE_INFO)
        file_info.pcwszFilePath = path
        file_info.hFile = None
        file_info.pgKnownSubject = None

        data = _WINTRUST_DATA()
        data.cbStruct = ctypes.sizeof(_WINTRUST_DATA)
        data.pPolicyCallbackData = None
        data.pSIPClientData = None
        data.dwUIChoice = WTD_UI_NONE  # absolutely no dialogs from this API
        data.fdwRevocationChecks = WTD_REVOKE_NONE
        data.dwUnionChoice = 1  # WTD_CHOICE_FILE
        data.pFile = ctypes.pointer(file_info)
        data.dwStateAction = WTD_STATEACTION_VERIFY
        data.hWVTStateData = None
        data.pwszURLReference = None
        data.dwProvFlags = WTD_CACHE_ONLY_URL_RETRIEVAL
        data.dwUIContext = 0
        data.pSignatureSettings = None

        guid = ctypes.byref(WINTRUST_ACTION_GENERIC_VERIFY_V2)
        result = _as_unsigned(wintrust.WinVerifyTrust(None, guid, ctypes.byref(data)))

        # Always close the state data; this is not optional on repeated calls.
        data.dwStateAction = WTD_STATEACTION_CLOSE
        wintrust.WinVerifyTrust(None, guid, ctypes.byref(data))

        if result == 0:
            return "Signature verified", AVAILABLE
        if result == TRUST_E_NOSIGNATURE:
            # WinVerifyTrust with WTD_CHOICE_FILE checks the embedded signature;
            # catalog-signed files legitimately report no embedded signature.
            return "No embedded signature detected", AVAILABLE
        return f"Verification failed (0x{result:08X})", VERIFICATION_FAILED
    except (OSError, AttributeError, ValueError, ctypes.ArgumentError):
        return NOT_AVAILABLE, VERIFICATION_FAILED


MAX_VERIFY_BYTES = 200 * 1024 * 1024  # avoid hashing huge files on the UI thread's machine


def verify_file(path: str) -> dict[str, Any]:
    """Full cached-friendly verification record for one executable path."""
    try:
        stat = os.stat(path)
        size, modified = stat.st_size, stat.st_mtime_ns
    except (OSError, ValueError):
        size, modified = -1, -1
    if size > MAX_VERIFY_BYTES:
        # Explicitly unchecked — never a verdict, never a fabricated value.
        return {
            "path": path,
            "size": size,
            "modified_ns": modified,
            "sha256": None,
            "hash_status": NOT_CHECKED,
            "signature_result": NOT_CHECKED,
            "signature_status": NOT_CHECKED,
        }
    sha, hash_status = sha256_file(path)
    result, signature_status = winverifytrust(path)
    return {
        "path": path,
        "size": size,
        "modified_ns": modified,
        "sha256": sha,
        "hash_status": hash_status,
        "signature_result": result,
        "signature_status": signature_status,
    }


def cache_key(path: str, size: int, modified_ns: int) -> tuple[str, int, int]:
    return (path, size, modified_ns)
