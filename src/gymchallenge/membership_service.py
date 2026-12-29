"""Shared membership enrollment validation and persistence."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from .archive_timeline import validate_archive_consistency
from .cycle_timeline import cycle_status, select_active_cycle
from .data_paths import data_path
from .loaders import load_cycles, load_system_events
from .membership_ops import has_membership
from .storage_json import load_list
from .storage_ops import append_row


class MembershipEnrollmentError(ValueError):
    """A membership enrollment request failed validation."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def record_membership(
    *,
    cycle_id: str,
    participant_id: str,
    joined_at: datetime,
    tz: ZoneInfo,
) -> dict:
    """Validate and persist a new cycle membership."""

    cycle_id = cycle_id.strip()
    participant_id = participant_id.strip()

    if not cycle_id or not participant_id:
        raise MembershipEnrollmentError(
            code="missing_fields",
            message="Cycle and participant are required.",
        )

    if joined_at.tzinfo is None or joined_at.utcoffset() is None:
        raise MembershipEnrollmentError(
            code="invalid_timestamp",
            message="Enrollment timestamp must be timezone-aware.",
        )

    cycles = load_cycles(
        load_list(data_path("cycles.json"))
    )

    cycle = next(
        (
            item for item in cycles
            if item.cycle_id == cycle_id
        ),
        None,
    )

    if cycle is None:
        raise MembershipEnrollmentError(
            code="cycle_not_found",
            message=f"Cycle not found: {cycle_id}",
        )

    select_active_cycle(
        cycles=cycles,
        now=joined_at,
        tz=tz,
    )

    if cycle_status(cycle, joined_at, tz) == "closed":
        raise MembershipEnrollmentError(
            code="cycle_closed",
            message="Cannot enroll participants in a closed cycle.",
        )

    participant_rows = load_list(
        data_path("participants.json")
    )

    participant = next(
        (
            row for row in participant_rows
            if row["participant_id"] == participant_id
        ),
        None,
    )

    if participant is None:
        raise MembershipEnrollmentError(
            code="participant_not_found",
            message=f"Participant not found: {participant_id}",
        )

    if participant.get("archived", False):
        raise MembershipEnrollmentError(
            code="participant_archived",
            message="Archived participants cannot be enrolled in cycles.",
        )

    system_events = load_system_events(
        load_list(data_path("system_events.json"))
    )

    validate_archive_consistency(
        participant_rows=participant_rows,
        events=system_events,
        participant_ids=[participant_id],
    )

    path = data_path("memberships.json")
    existing = load_list(path)

    if has_membership(
        existing,
        cycle_id=cycle_id,
        participant_id=participant_id,
    ):
        raise MembershipEnrollmentError(
            code="duplicate_membership",
            message="Participant is already a member of that cycle.",
        )

    row = {
        "cycle_id": cycle_id,
        "participant_id": participant_id,
        "active_in_cycle": True,
        "joined_at": joined_at.isoformat(),
        "left_at": None,
        "inactive_reason": None,
        "inactive_effective_score_day": None,
    }

    append_row(path, row)

    return row
