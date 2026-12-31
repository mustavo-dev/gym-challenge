from __future__ import annotations

from datetime import datetime, time

from src.gymchallenge.cycle_timeline import select_active_cycle
from src.gymchallenge.scoring_time import is_within_checkin_window
from src.gymchallenge.data_paths import data_path
from src.gymchallenge.display_names import build_display_name_map
from src.gymchallenge.loaders import load_cycles, load_memberships
from src.gymchallenge.storage_json import load_list
from src.gymchallenge.membership_ops import is_membership_eligible_at
from src.ui.config import get_ui_timezone


def get_submit_page_context(now: datetime | None = None) -> dict:
    """Return active-cycle submit context for the participant submit page."""
    cycle_rows = load_list(data_path("cycles.json"))
    membership_rows = load_list(data_path("memberships.json"))
    participant_rows = load_list(data_path("participants.json"))

    archived_map = {
        row["participant_id"]: bool(row.get("archived", False))
        for row in participant_rows
    }

    cycles = load_cycles(cycle_rows)
    memberships = load_memberships(membership_rows)
    display_name_map = build_display_name_map(participant_rows)

    ui_tz = get_ui_timezone()

    if now is None:
        now = datetime.now(ui_tz)

    active_cycle = select_active_cycle(
        cycles=cycles,
        now=now,
        tz=ui_tz,
    )

    if active_cycle is None:
        return {
            "active_cycle": None,
            "participant_choices": [],
            "cycles": cycles,
            "memberships": memberships,
            "submit_enabled": False,
            "submit_message": (
                "No active cycle is currently accepting submissions."
            ),
        }

    cycle_memberships = [
        membership
        for membership in memberships
        if membership.cycle_id == active_cycle.cycle_id
    ]

    participant_choices = []
    seen_ids = set()

    for membership in cycle_memberships:
        participant_id = membership.participant_id

        if participant_id in seen_ids:
            continue

        if archived_map.get(participant_id, False):
            continue

        if not is_membership_eligible_at(
            membership=membership,
            timestamp=now,
        ):
            continue

        participant_choices.append(
            {
                "participant_id": participant_id,
                "display_name": display_name_map.get(
                    participant_id,
                    participant_id,
                ),
            }
        )

        seen_ids.add(participant_id)

    participant_choices.sort(
        key=lambda row: row["display_name"].lower()
    )

    submit_enabled = is_within_checkin_window(now, ui_tz)
    submit_message = ""

    if not submit_enabled:
        local_now = now.astimezone(ui_tz)

        next_opening = datetime.combine(
            local_now.date(),
            time(20, 0),
            tzinfo=ui_tz,
        )

        submit_message = (
            "The daily scoring window is closed. "
            "Next scoring window opens: "
            f"{next_opening:%Y-%m-%d %H:%M %Z}."
        )

    return {
        "active_cycle": active_cycle,
        "participant_choices": participant_choices,
        "cycles": cycles,
        "memberships": memberships,
        "submit_enabled": submit_enabled,
        "submit_message": submit_message,
    }
