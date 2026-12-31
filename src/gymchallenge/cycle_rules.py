from __future__ import annotations

from datetime import date


def score_day_in_cycle(score_day: date, cycle_start: date, cycle_end: date) -> bool:
    """
    Return True if score_day is within the cycle boundaries (inclusive).
    """
    return cycle_start <= score_day <= cycle_end
