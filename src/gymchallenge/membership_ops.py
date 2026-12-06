from __future__ import annotations

from typing import Any
from datetime import datetime, timezone
from .models import Membership


def has_membership(rows: list[dict[str, Any]], cycle_id: str, participant_id: str) -> bool:
    for r in rows:
        if r.get("cycle_id") == cycle_id and r.get("participant_id") == participant_id:
            return True
    return False

def _validate_timezone(dt: datetime, field_name: str) -> None:
    """
    Validate that a datetime is timezone-aware.

    Both timezone information and a defined UTC offset are required.
    Raises ValueError if validation fails.
    """
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")

def is_membership_eligible_at(membership: Membership, timestamp: datetime) -> bool:
    """
    Determine membership eligibility at a specific timestamp.

    Enrollment is inclusive; departure is exclusive.
    A missing departure timestamp means membership is ongoing, once enrollment has occurred.
    Comparisons use UTC to ensure chronological accuracy.
    Inactive participants remain eligible while enrolled.
    Raises ValueError for naive datetimes.
    """
    _validate_timezone(dt=timestamp, field_name="Timestamp")
    _validate_timezone(dt=membership.joined_at, field_name="Joined at")

    if membership.left_at is not None:
        _validate_timezone(dt=membership.left_at, field_name="Left at")

    timestamp_utc = timestamp.astimezone(timezone.utc)
    joined_at_utc = membership.joined_at.astimezone(timezone.utc)

    if timestamp_utc < joined_at_utc:
        return False

    if membership.left_at is not None:
        left_at_utc = membership.left_at.astimezone(timezone.utc)
        if timestamp_utc >= left_at_utc:
            return False

    return True