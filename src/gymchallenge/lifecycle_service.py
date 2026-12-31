"""Shared lifecycle evaluation, reconciliation, and persistence services."""
from datetime import date, datetime, timedelta
from dataclasses import replace
from typing import Any
from zoneinfo import ZoneInfo

from .cycle_timeline import cycle_status, select_active_cycle
from .data_paths import data_path
from .models import Cycle, Membership, Submission, MembershipEvent
from .lifecycle_evaluator import LifecycleTransition, evaluate_lifecycle
from .storage_json import load_list, save_list
from .system_event_ops import append_missing_lifecycle_events
from .participant_store import validate_operational_participant
from .membership_event_ops import append_membership_event
from .submission_ops import filter_valid_submissions
from .scoring_engine import apply_auto_inactive, compute_daily_scores, reactivate_member
from .archive_timeline import(
    ArchiveTimeline,
    build_archive_timelines,
    validate_archive_consistency,
)
from .scoring_time import(
    first_eligible_score_day,
    last_completed_score_day,
    last_eligible_score_day,
)
from .loaders import(
    load_cycles,
    load_memberships,
    load_submissions,
    load_system_events,
    load_membership_events,
)

def collect_lifecycle_transitions(
    cycle: Cycle,
    memberships: list[Membership],
    submissions: list[Submission],
    events: list[MembershipEvent],
    as_of: datetime,
    tz: ZoneInfo,
    archive_timelines: dict[str, ArchiveTimeline] | None = None,
) -> list[LifecycleTransition]:
    """
    Reconstruct automatic lifecycle transitions for the selected cycle.

    Validate participant submissions and evaluate eligible membership
    history using the supplied timestamp, timezone, and manual events.

    Return chronologically ordered transitions without modifying or
    persisting the supplied data.
    """
    archive_timelines = archive_timelines or {}
    cycle_memberships = [
        membership
        for membership in memberships
        if membership.cycle_id == cycle.cycle_id
    ]

    participant_ids = sorted({
        membership.participant_id
        for membership in cycle_memberships
    })

    valid_submissions = filter_valid_submissions(
        submissions=submissions,
        memberships=cycle_memberships,
        cycle=cycle,
        as_of=as_of,
        tz=tz,
        archive_timelines=archive_timelines,
    )

    daily = compute_daily_scores(
        participant_ids=participant_ids,
        submissions=valid_submissions,
        tz=tz,
        cycle_start=cycle.start_day,
        cycle_end=cycle.end_day,
        missing_points=-3,
        archive_timelines=archive_timelines,
    )

    transitions: list[LifecycleTransition] = []

    for membership in cycle_memberships:
        membership_transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle.start_day,
            cycle_end=cycle.end_day,
            as_of=as_of,
            tz=tz,
            events=events,
            archive_timeline=archive_timelines.get(membership.participant_id),
        )

        transitions.extend(membership_transitions)

    transitions.sort(
        key=lambda transition: (
            transition.effective_score_day,
            transition.participant_id,
        )
    )

    return transitions

def reconcile_membership_state(
    membership: Membership,
    transitions: list[LifecycleTransition],
    events: list[MembershipEvent],
    as_of: datetime,
    tz: ZoneInfo,
) -> Membership:
    """
    Reconstruct membership state from lifecycle transitions and manual events.

    Automatic transitions must be prevalidated for the membership's
    cycle and evaluation timestamp. Manual events are filtered by
    membership identity, creation time, and effective score day.

    Reconcile derived inactivity state without modifying the original
    membership or supplied event and transition collections.

    Raise ValueError when persisted manual inactivity has no matching
    membership event.
    """
    updated_membership = membership

    if (
        not membership.active_in_cycle
        and membership.inactive_reason == "manual"
    ):
        has_manual_event = any(
            event.cycle_id == membership.cycle_id
            and event.participant_id == membership.participant_id
            and event.event_type == "manual_inactive"
            and event.effective_score_day == membership.inactive_effective_score_day
            for event in events
        )

        if not has_manual_event:
            raise ValueError("Manual inactivity event not found")

    if membership.inactive_reason in {"auto", "manual"}:
        updated_membership = replace(
            membership,
            active_in_cycle=True,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

    combined_transitions = list(transitions)

    effective_day_limit = last_completed_score_day(as_of, tz) + timedelta(days=1)

    for event in events:
        if (
            event.cycle_id == membership.cycle_id
            and event.participant_id == membership.participant_id
            and event.event_type in {"manual_inactive", "manual_reactivate"}
            and event.created_at <= as_of
            and event.effective_score_day <= effective_day_limit
        ):
            combined_transitions.append(
                LifecycleTransition(
                    participant_id=event.participant_id,
                    event_type=event.event_type,
                    effective_score_day=event.effective_score_day
                )
            )

    event_priority = {
        "auto_inactive": 0,
        "manual_inactive": 1,
        "manual_reactivate": 2,
        "auto_reactivate_submission": 3,
    }

    combined_transitions.sort(
        key=lambda transition: (
            transition.effective_score_day,
            event_priority.get(transition.event_type, 4),
        )
    )

    for transition in combined_transitions:
        if transition.participant_id != membership.participant_id:
            continue
        if transition.event_type == "auto_inactive":
            updated_membership = apply_auto_inactive(
                memberships=[updated_membership],
                updates={transition.participant_id: transition.effective_score_day},
            )[0]
        elif transition.event_type == "manual_inactive":
            updated_membership = replace(
                updated_membership,
                active_in_cycle=False,
                inactive_reason="manual",
                inactive_effective_score_day=transition.effective_score_day,
            )
        elif transition.event_type in {"auto_reactivate_submission", "manual_reactivate"}:
            updated_membership = reactivate_member(
                memberships=[updated_membership],
                participant_id=transition.participant_id,
                effective_day=transition.effective_score_day,
                reason="Lifecycle reactivation",
            )[0]

    return updated_membership

def reconcile_cycle_lifecycle(
    cycle: Cycle,
    as_of: datetime,
    tz: ZoneInfo,
) -> list[dict[str, Any]]:
    """
    Reconcile and persist lifecycle history for the selected cycle.

    Reconstruct automatic transitions, reconcile membership state,
    and append missing lifecycle events before saving changed
    membership rows.

    Preserve unrelated cycle data and avoid duplicate lifecycle events
    during sequential reconciliation.

    Return only newly persisted lifecycle event rows.
    """
    cycles = load_cycles(
        load_list(data_path("cycles.json"))
    )

    select_active_cycle(
        cycles=cycles,
        now=as_of,
        tz=tz,
    )

    memberships_path = data_path("memberships.json")
    events_path = data_path("membership_events.json")

    membership_rows = load_list(memberships_path)
    event_rows = load_list(events_path)

    memberships = load_memberships(membership_rows)
    submissions = load_submissions(
        load_list(data_path("submissions.json"))
    )
    events = load_membership_events(event_rows)

    system_events = load_system_events(
        load_list(data_path("system_events.json"))
    )

    participant_rows = load_list(data_path("participants.json"))

    validate_archive_consistency(
        participant_rows=participant_rows,
        events=system_events,
        participant_ids={
            membership.participant_id
            for membership in memberships
            if membership.cycle_id == cycle.cycle_id
        },
    )

    archive_timelines = build_archive_timelines(
        participant_ids={
            membership.participant_id
            for membership in memberships
            if membership.cycle_id == cycle.cycle_id
        },
        events=system_events,
        as_of=as_of,
    )

    transitions = collect_lifecycle_transitions(
        cycle=cycle,
        memberships=memberships,
        submissions=submissions,
        events=events,
        as_of=as_of,
        tz=tz,
        archive_timelines=archive_timelines,
    )

    memberships_changed = False

    for row, membership in zip(membership_rows, memberships):
        if membership.cycle_id != cycle.cycle_id:
            continue

        updated_membership = reconcile_membership_state(
            membership=membership,
            transitions=transitions,
            events=events,
            as_of=as_of,
            tz=tz,
        )

        if updated_membership == membership:
            continue

        row["active_in_cycle"] = updated_membership.active_in_cycle
        row["inactive_reason"] = updated_membership.inactive_reason
        row["inactive_effective_score_day"] = (
            updated_membership.inactive_effective_score_day.isoformat()
            if updated_membership.inactive_effective_score_day is not None
            else None
        )

        memberships_changed = True

    written = append_missing_lifecycle_events(
        path=events_path,
        existing_rows=event_rows,
        cycle_id=cycle.cycle_id,
        transitions=transitions,
        created_at=as_of,
    )

    if memberships_changed:
        save_list(memberships_path, membership_rows)

    return written

def record_manual_lifecycle_event(
    cycle_id: str,
    participant_id: str,
    event_type: str,
    effective_score_day: date,
    reason: str,
    as_of: datetime,
    tz: ZoneInfo,
    actor: str,
) -> dict[str, Any]:
    """Validate and record a manual membership lifecycle event."""

    reason = reason.strip()

    if not reason:
        raise ValueError("reason is required")

    if event_type not in {"manual_inactive", "manual_reactivate"}:
        raise ValueError("Invalid manual lifecycle event type")

    cycles = load_cycles(
        load_list(data_path("cycles.json"))
    )

    select_active_cycle(
        cycles=cycles,
        now=as_of,
        tz=tz,
    )

    cycle = next(
        (c for c in cycles if c.cycle_id == cycle_id),
        None,
    )

    if cycle is None:
        raise ValueError("Cycle not found")

    status = cycle_status(cycle, as_of, tz)

    memberships = load_memberships(
        load_list(data_path("memberships.json"))
    )

    membership = next(
        (
            m for m in memberships
            if m.cycle_id == cycle_id
            and m.participant_id == participant_id
        ),
        None,
    )

    if membership is None:
        raise ValueError("Membership not found")

    if not cycle.start_day <= effective_score_day <= cycle.end_day:
        raise ValueError("Effective score day outside cycle")

    if effective_score_day < first_eligible_score_day(
        membership.joined_at,
        tz,
    ):
        raise ValueError(
            "Effective score day before membership eligibility"
        )

    if (
        membership.left_at is not None
        and effective_score_day > last_eligible_score_day(
            membership.left_at,
            tz,
        )
    ):
        raise ValueError(
            "Effective score day after membership eligibility"
        )

    participant_rows = load_list(
        data_path("participants.json")
    )

    system_events = load_system_events(
        load_list(data_path("system_events.json"))
    )

    validate_archive_consistency(
        participant_rows=participant_rows,
        events=system_events,
        participant_ids={
            membership.participant_id
            for membership in memberships
            if membership.cycle_id == cycle_id
        },
    )

    validate_operational_participant(
        rows=participant_rows,
        participant_id=participant_id,
    )

    row = append_membership_event(
        path=data_path("membership_events.json"),
        cycle_id=cycle_id,
        participant_id=participant_id,
        event_type=event_type,
        effective_score_day=effective_score_day,
        reason=reason,
        created_at=as_of,
        actor=actor,
    )

    if status != "planned":
        reconcile_cycle_lifecycle(
            cycle=cycle,
            as_of=as_of,
            tz=tz,
        )

    return row
