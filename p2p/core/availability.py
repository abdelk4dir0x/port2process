"""Facts-only vocabulary.

Every value shown to the user must come from a real data source. When a value
cannot be obtained we show one of the fixed statuses below. An unavailable
value is never a conclusion about a file or process.

This module deliberately contains no scores, conclusions, or thresholds.
"""

from __future__ import annotations

from functools import lru_cache

AVAILABLE = "Available"
NOT_AVAILABLE = "Not available"
ACCESS_DENIED = "Access denied"
NOT_CHECKED = "Not checked"
VERIFICATION_FAILED = "Verification failed"

ALL_STATUSES = (
    AVAILABLE,
    NOT_AVAILABLE,
    ACCESS_DENIED,
    NOT_CHECKED,
    VERIFICATION_FAILED,
)

# Statuses that mean "no trustworthy value was obtained".
UNRESOLVED = frozenset({NOT_AVAILABLE, ACCESS_DENIED, NOT_CHECKED, VERIFICATION_FAILED})


def present(value: object, *, unavailable: str = NOT_AVAILABLE) -> object:
    """Return a real value, or an explicit availability status.

    ``None``, empty strings and empty containers are never displayed as if
    they were meaningful data.
    """
    if value is None:
        return unavailable
    if isinstance(value, str) and not value.strip():
        return unavailable
    if isinstance(value, (list, tuple, dict, set)) and not value:
        return unavailable
    return value


def is_known(value: object) -> bool:
    """True when *value* is a real observation rather than a status marker."""
    return not (value is None or (isinstance(value, str) and value in ALL_STATUSES))


def format_count(n: int, singular: str, plural: str | None = None) -> str:
    """Plain factual count sentence fragment, e.g. '4 established connections'."""
    word = singular if n == 1 else (plural or singular + "s")
    return f"{n} {word}"


def format_duration(seconds: float) -> str:
    """Human duration from a real start time; never a guess."""
    seconds = max(0.0, float(seconds))
    if seconds < 1:
        return "less than a second"
    days, rem = divmod(int(seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days} day{'s' if days != 1 else ''}")
    if hours:
        parts.append(f"{hours} hour{'s' if hours != 1 else ''}")
    if minutes and len(parts) < 2:
        parts.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
    if not parts:
        parts.append(f"{secs} second{'s' if secs != 1 else ''}")
    elif len(parts) < 2 and secs:
        parts.append(f"{secs} second{'s' if secs != 1 else ''}")
    return " ".join(parts[:2])


@lru_cache(maxsize=8192)
def _format_epoch(epoch: float) -> str:
    import datetime

    try:
        return datetime.datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OSError, OverflowError):
        return NOT_AVAILABLE


def format_timestamp(epoch: float | None, *, unavailable: str = NOT_AVAILABLE) -> str:
    """Local-time timestamp; explicit status when there is no observation."""
    if epoch is None:
        return unavailable
    result = _format_epoch(float(epoch))
    return unavailable if result == NOT_AVAILABLE else result
