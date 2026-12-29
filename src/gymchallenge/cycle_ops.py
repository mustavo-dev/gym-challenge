from __future__ import annotations

from datetime import date
from typing import Any


SEASONS = {"spring", "summer", "fall", "winter"}

MIN_CYCLE_YEAR = 2000
MAX_CYCLE_YEAR = 2099


def build_cycle_id(season: str, year: int) -> str:
    season_n = season.strip().lower()
    if season_n not in SEASONS:
        raise ValueError("season must be one of: spring, summer, fall, winter")

    if not MIN_CYCLE_YEAR <= year <= MAX_CYCLE_YEAR:
        raise ValueError(
            f"year must be between {MIN_CYCLE_YEAR} and {MAX_CYCLE_YEAR}"
        )

    return f"{season_n}{year % 100:02d}"


def build_cycle_name(season: str, year: int) -> str:
    season_n = season.strip().lower()
    if season_n not in SEASONS:
        raise ValueError("season must be one of: spring, summer, fall, winter")

    return f"{season_n.capitalize()} {year}"

def has_cycle_id(rows: list[dict[str, Any]], cycle_id: str) -> bool:
    for r in rows:
        if r.get("cycle_id") == cycle_id:
            return True
    return False
