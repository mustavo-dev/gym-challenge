"""UI service functions for admin correction views."""

from __future__ import annotations

from typing import Any

from src.gymchallenge.data_paths import data_path
from src.gymchallenge.display_names import build_display_name_map
from src.gymchallenge.loaders import load_corrections
from src.gymchallenge.storage_json import load_list
from src.ui.services.timestamp_sort import timestamp_sort_key


def get_corrections_for_list() -> list[dict[str, Any]]:
    """Return correction rows in chronological newest-first order."""

    participant_rows = load_list(data_path("participants.json"))
    display_name_map = build_display_name_map(participant_rows)

    correction_rows = load_list(data_path("corrections.json"))
    corrections = load_corrections(correction_rows)

    corrections = sorted(
        reversed(corrections),
        key=lambda correction: timestamp_sort_key(
            correction.created_at
        ),
        reverse=True,
    )

    items: list[dict[str, Any]] = []

    for correction in corrections:
        items.append(
            {
                "correction_id": correction.correction_id,
                "cycle_id": correction.cycle_id,
                "participant_id": correction.participant_id,
                "display_name": display_name_map.get(
                    correction.participant_id,
                    correction.participant_id,
                ),
                "score_day": correction.score_day.isoformat(),
                "new_points": correction.new_points,
                "reason": correction.reason,
                "created_display": correction.created_at.isoformat(
                    sep=" ",
                    timespec="minutes",
                ),
                "admin_display": correction.admin.title(),
            }
        )

    return items
