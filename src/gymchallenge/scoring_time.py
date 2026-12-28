from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def _to_tz(dt: datetime, tz: ZoneInfo) -> datetime:
    """
    Return dt converted to tz.

    Requirements:
    - dt must be timezone-aware (dt.tzinfo is not None)
    - Result must be tz-aware in the target timezone
    """
    if dt.tzinfo is None:
        raise ValueError("dt must be timezone-aware")
    return dt.astimezone(tz)


def is_within_checkin_window(dt: datetime, tz: ZoneInfo) -> bool:
    """
    Check-in window is:
      - from 20:00 (inclusive) to 12:00 next day (exclusive) in tz.

    That means valid times are:
      - 20:00–23:59:59...
      - 00:00–11:59:59...

    Invalid times are:
      - 12:00–19:59:59...

    Return True if dt is within the window, else False.
    """
    local = _to_tz(dt, tz)
    t = local.timetz()

    # Valid if time >= 20:00 OR time < 12:00
    return (t >= time(20, 0, tzinfo=local.tzinfo)) or (t < time(12, 0, tzinfo=local.tzinfo))


def score_day_for_timestamp(dt: datetime, tz: ZoneInfo) -> date | None:
    """
    Map a timestamp to a "score day" label (date).

    Rule:
    - If dt is outside the check-in window (12:00–19:59), return None.
    - If dt local time is 20:00–23:59 => score_day = local date of dt
    - If dt local time is 00:00–11:59 => score_day = local date of dt minus 1 day

    Examples (Berlin):
    - 2026-03-02 20:00 => score_day 2026-03-02
    - 2026-03-03 01:00 => score_day 2026-03-02
    - 2026-03-03 12:00 => None
    """
    if not is_within_checkin_window(dt, tz):
        return None

    local = _to_tz(dt, tz)
    local_time = local.timetz()

    if local_time >= time(20, 0, tzinfo=local.tzinfo):
        return local.date()

    # local_time must be < 12:00 here
    return (local.date() - timedelta(days=1))

def first_eligible_score_day(joined_at: datetime, tz: ZoneInfo) -> date:
    """
    Return the first eligible score day for a participant.

    Rules:
    - If joined_at falls within an open scoring window,
      return that window's score day.
    - If joined_at falls outside an open scoring window,
      return the next scoring window's socre day.

    Requirements:
    - joined_at must be timezone-aware.
    - Eligibility is determined in the configured timezone.

    Examples (Berlin):
    - 2026-03-05 09:00 => 2026-03-04
    - 2026-03-05 12:00 => 2026-03-05
    - 2026-03-05 15:00 => 2026-03-05
    - 2026-03-05 20:00 => 2026-03-05
    """
    score_day = score_day_for_timestamp(dt=joined_at, tz=tz)

    if score_day is not None:
        return score_day

    local = _to_tz(joined_at, tz)

    return local.date()

def last_eligible_score_day(left_at: datetime, tz: ZoneInfo) -> date:
    """
    Return the last eligible score day for a participant.

    Rules:
    - If left_at falls within an open scoring window,
      return that window's score day.
    - If left_at falls outside an open scoring window,
      return the previous scoring window's socre day.

    Requirements:
    - left_at must be timezone-aware.
    - Eligibility is determined in the configured timezone.

    Examples (Berlin):
    - 2026-03-05 09:00 => 2026-03-04
    - 2026-03-05 12:00 => 2026-03-04
    - 2026-03-05 15:00 => 2026-03-04
    - 2026-03-05 20:00 => 2026-03-05
    """
    score_day = score_day_for_timestamp(dt=left_at, tz=tz)

    if score_day is not None:
        return score_day

    local = _to_tz(left_at, tz)

    return (local.date() - timedelta(days=1))

def last_completed_score_day(as_of: datetime, tz: ZoneInfo) -> date:
    """
    Return the most recent score day whose scoring window has closed.

    Rules:
    - Before 12:00 local time, return the local date minus two days.
    - At or after 12:00, return the local date minus one day.

    Requirements:
    - as_of must be timezone-aware.
    - The cutoff is determined in the configured timezone.

    Cycle and membership boundaries are applied by the caller.
    """
    local = _to_tz(as_of, tz)

    if local.time() < time(12, 0):
        return (local.date() - timedelta(days=2))

    else:
        return (local.date() - timedelta(days=1))

def score_day_window_end(score_day: date, tz: ZoneInfo) -> datetime:
    """Return the exclusive closing timestamp for a score day."""
    return datetime.combine(
        score_day + timedelta(days=1),
        time(12, 0),
        tzinfo=tz,
    )
