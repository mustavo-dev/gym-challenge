from __future__ import annotations

from datetime import datetime, date
from typing import Any

from .membership_event_store import has_matching_event
from .membership_event_ops import append_membership_event
from .lifecycle_evaluator import LifecycleTransition


def append_missing_auto_inactive_events(
    path: str,
    existing_rows: list[dict[str, Any]],
    cycle_id: str,
    updates: dict[str, date],
    created_at: datetime,
) -> list[dict[str, Any]]:
    """
    For each participant_id -> effective_score_day in updates,
    append an auto_inactive event only if an identical event is not already present.
    Returns the list of newly written event rows.
    """
    written: list[dict[str, Any]] = []

    for participant_id, effective_day in updates.items():
        effective_day_str = effective_day.isoformat()

        if has_matching_event(
            existing_rows,
            cycle_id=cycle_id,
            participant_id=participant_id,
            event_type="auto_inactive",
            effective_score_day=effective_day_str,
        ):
            continue

        row = append_membership_event(
            path=path,
            cycle_id=cycle_id,
            participant_id=participant_id,
            event_type="auto_inactive",
            effective_score_day=effective_day,
            reason="4 consecutive missed days",
            created_at=created_at,
            actor="system",
        )
        written.append(row)
        existing_rows.append(row)

    return written

def append_missing_auto_reactivate_events(
    path: str,
    existing_rows: list[dict[str, Any]],
    cycle_id: str,
    updates: dict[str, date],
    created_at: datetime,
) -> list[dict[str, Any]]:
    """
    For each participant_id -> effective_score_day in updates,
    append an auto_reactivate_submission event only if an identical event is not already present.
    Returns the list of newly written event rows.
    """
    written: list[dict[str, Any]] = []

    for participant_id, effective_day in updates.items():
        effective_day_str = effective_day.isoformat()

        if has_matching_event(
            existing_rows,
            cycle_id=cycle_id,
            participant_id=participant_id,
            event_type="auto_reactivate_submission",
            effective_score_day=effective_day_str,
        ):
            continue

        row = append_membership_event(
            path=path,
            cycle_id=cycle_id,
            participant_id=participant_id,
            event_type="auto_reactivate_submission",
            effective_score_day=effective_day,
            reason="Valid participant submission reactivated member",
            created_at=created_at,
            actor="system",
        )
        written.append(row)
        existing_rows.append(row)

    return written

def append_missing_lifecycle_events(
        path: str,
        existing_rows: list[dict[str, Any]],
        cycle_id: str,
        transitions: list[LifecycleTransition],
        created_at: datetime,
) -> list[dict[str, Any]]:
    """
    Persist missing automatic lifecycle transitions in supplied order.

    Supports multiple inactivity and reactivation transitions for the
    same participant within a single cycle.

    Duplicate events are identified by cycle ID, participant ID, event
    type, and effective score day, regardless of creation timestamp.

    Each successfully persisted event is appended to the supplied
    existing_rows list and the list of newly written events.

    Preserves existing event history and supports repeated sequential
    evaluations without creating duplicate events.

    Returns only newly persisted membership event rows.

    Storage exceptions propagate to the caller. This function does not
    provide transactional or concurrent-write protection.
    """
    written: list[dict[str, Any]] = []

    for transition in transitions:
        if transition.event_type == "auto_inactive":
            reason = "4 consecutive missed days"
        elif transition.event_type == "auto_reactivate_submission":
            reason = "Valid participant submission reactivated member"
        else:
            raise ValueError("Unsupported lifecycle transition type")

        if has_matching_event(
            rows=existing_rows,
            cycle_id=cycle_id,
            participant_id=transition.participant_id,
            event_type=transition.event_type,
            effective_score_day=transition.effective_score_day.isoformat(),
        ):
            continue

        row = append_membership_event(
            path=path,
            cycle_id=cycle_id,
            participant_id=transition.participant_id,
            event_type=transition.event_type,
            effective_score_day=transition.effective_score_day,
            reason=reason,
            created_at=created_at,
            actor="system"
        )

        written.append(row)
        existing_rows.append(row)

    return written
