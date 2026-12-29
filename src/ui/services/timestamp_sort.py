"""Shared chronological sorting for administrative display models."""

from __future__ import annotations

from datetime import datetime, timezone


def timestamp_sort_key(value: str | datetime) -> datetime:
    """Return a timezone-aware UTC timestamp for chronological sorting."""

    timestamp = (
        datetime.fromisoformat(value)
        if isinstance(value, str)
        else value
    )

    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError(
            "Stored timestamp must be timezone-aware."
        )

    return timestamp.astimezone(timezone.utc)
