"""Shared cycle creation validation and persistence."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from .cycle_ops import (
    MIN_CYCLE_YEAR,
    MAX_CYCLE_YEAR,
    build_cycle_id,
    build_cycle_name,
    has_cycle_id,
)
from .cycle_timeline import cycle_overlaps_existing
from .data_paths import data_path
from .loaders import load_cycles
from .models import Cycle
from .storage_json import load_list
from .storage_ops import append_row


class CycleCreationError(ValueError):
    """A cycle creation request failed validation."""


def get_cycle_creation_limits(
    now: datetime,
    tz: ZoneInfo,
) -> dict:
    """Return current cycle creation limits in the gym timezone."""

    if now.tzinfo is None or now.utcoffset() is None:
        raise CycleCreationError(
            "Cycle creation timestamp must be timezone-aware."
        )

    local_today = now.astimezone(tz).date()

    return {
        "minimum_year": max(MIN_CYCLE_YEAR, local_today.year),
        "maximum_year": MAX_CYCLE_YEAR,
        "earliest_start_day": local_today,
    }


def _parse_cycle_date(value: str, field_name: str) -> date:
    """Parse a calendar date in YYYY-MM-DD format."""

    try:
        parsed = date.fromisoformat(value.strip())

        if parsed.isoformat() != value.strip():
            raise ValueError

    except ValueError as exc:
        raise CycleCreationError(
            f"{field_name} must be a valid YYYY-MM-DD date."
        ) from exc

    return parsed


def record_cycle(
    *,
    season: str,
    year: str | int,
    start_day: str,
    end_day: str,
    created_at: datetime,
    tz: ZoneInfo,
) -> dict:
    """Validate and persist a new challenge cycle."""

    limits = get_cycle_creation_limits(
        now=created_at,
        tz=tz,
    )

    season = season.strip().lower()

    if not all(
        (
            season,
            str(year).strip(),
            start_day.strip(),
            end_day.strip(),
        )
    ):
        raise CycleCreationError(
            "All cycle fields are required."
        )

    try:
        cycle_year = int(str(year).strip())
    except ValueError as exc:
        raise CycleCreationError(
            "Year must be a valid integer."
        ) from exc

    if not (
        limits["minimum_year"]
        <= cycle_year
        <= limits["maximum_year"]
    ):
        raise CycleCreationError(
            f"Year must be between "
            f"{limits['minimum_year']} and "
            f"{limits['maximum_year']}."
        )

    start = _parse_cycle_date(start_day, "Start day")
    end = _parse_cycle_date(end_day, "End day")

    if start < limits["earliest_start_day"]:
        raise CycleCreationError(
            "Cycle start day cannot be before today's "
            "date in the configured gym timezone."
        )

    if end < start:
        raise CycleCreationError(
            "End day must be on or after start day."
        )

    if end == date.max:
        raise CycleCreationError(
            "End day must allow calculation of the cycle closing window."
        )

    if cycle_year != start.year:
        raise CycleCreationError(
            "Cycle year must match the start day's year."
        )

    try:
        cycle_id = build_cycle_id(season, cycle_year)
        name = build_cycle_name(season, cycle_year)
    except ValueError as exc:
        raise CycleCreationError(str(exc)) from exc

    path = data_path("cycles.json")
    rows = load_list(path)

    if has_cycle_id(rows, cycle_id):
        raise CycleCreationError(
            f"Cycle already exists: {cycle_id}"
        )

    cycle = Cycle(
        cycle_id=cycle_id,
        name=name,
        start_day=start,
        end_day=end,
        created_at=created_at,
    )

    existing_cycles = load_cycles(rows)

    if cycle_overlaps_existing(
        cycle,
        existing_cycles,
        tz,
    ):
        raise CycleCreationError(
            "Cycle window overlaps an existing cycle."
        )

    row = {
        "cycle_id": cycle.cycle_id,
        "name": cycle.name,
        "start_day": cycle.start_day.isoformat(),
        "end_day": cycle.end_day.isoformat(),
        "created_at": cycle.created_at.isoformat(),
    }

    append_row(path, row)

    return row
