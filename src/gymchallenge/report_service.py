from __future__ import annotations

import csv

from io import StringIO

from dataclasses import dataclass
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from .archive_timeline import build_archive_timelines
from .correction_ops import correction_timestamp_utc
from .models import Cycle, MembershipEvent
from .cycle_timeline import cycle_status, select_active_cycle
from .display_names import build_display_name_map
from .scoring_time import score_day_for_timestamp, last_completed_score_day
from .scoring_engine import compute_daily_scores, build_leaderboard
from .submission_ops import filter_valid_submissions
from .data_paths import data_path
from .storage_json import load_list
from .lifecycle_service import(
    collect_lifecycle_transitions,
    reconcile_cycle_lifecycle,
    reconcile_membership_state,
)
from .loaders import(
    load_cycles,
    load_memberships,
    load_membership_events,
    load_submissions,
    load_system_events,
    load_corrections,
)

@dataclass(frozen=True)
class ReportPeriod:
    start_day: date
    end_day: date
    last_completed_day: date | None

@dataclass(frozen=True)
class ReportResult:
    cycle_id: str
    period: ReportPeriod
    leaderboard: list[tuple[str, int]]
    display_name_map: dict[str, str]

def resolve_report_period(
        cycle: Cycle,
        as_of: datetime,
        tz: ZoneInfo
    ) -> ReportPeriod:

    status = cycle_status(
        cycle=cycle,
        now=as_of,
        tz=tz,
    )

    if status == "planned":
        raise ValueError("Cycle has not started")

    if status == "closed":
        return ReportPeriod(
            start_day=cycle.start_day,
            end_day=cycle.end_day,
            last_completed_day=cycle.end_day,
        )

    last_completed_day = last_completed_score_day(as_of, tz)

    current_score_day = score_day_for_timestamp(
        dt=as_of,
        tz=tz,
    )

    if current_score_day is None:
        report_end_day = last_completed_day
    else:
        report_end_day = current_score_day

    if last_completed_day < cycle.start_day:
        last_completed_day = None

    return ReportPeriod(
        start_day=cycle.start_day,
        end_day=report_end_day,
        last_completed_day=last_completed_day,
    )

def build_cycle_report(
        *,
        cycle_id: str,
        cycles,
        memberships,
        membership_events,
        submissions,
        corrections,
        participant_rows,
        as_of: datetime,
        tz: ZoneInfo,
        include_inactive: bool = False,
        system_events: list[dict] | None = None,
) -> ReportResult:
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

    period = resolve_report_period(
        cycle=cycle,
        as_of=as_of,
        tz=tz,
    )

    cycle_is_closed = (
        cycle_status(cycle, as_of, tz) == "closed"
    )

    archived_participant_ids = {
        row["participant_id"]
        for row in participant_rows
        if row.get("archived", False)
    }

    cycle_memberships = [
        membership
        for membership in memberships
        if membership.cycle_id == cycle_id
        and (
            cycle_is_closed
            or membership.participant_id
            not in archived_participant_ids
        )
    ]

    cycle_membership_events = [
        e for e in membership_events
        if e.cycle_id == cycle_id
    ]

    cycle_corrections = [
        correction
        for correction in corrections
        if correction.cycle_id == cycle_id
        and correction_timestamp_utc(correction.created_at)
        <= as_of.astimezone(timezone.utc)
    ]

    participant_ids = sorted({
        m.participant_id
        for m in cycle_memberships
    })

    archive_timelines = build_archive_timelines(
        participant_ids=participant_ids,
        events=system_events or [],
        as_of=as_of,
    )

    valid_submissions = filter_valid_submissions(
        submissions=submissions,
        memberships=cycle_memberships,
        cycle=cycle,
        as_of=as_of,
        tz=tz,
        archive_timelines=archive_timelines,
    )

    pending_score_day = (
        period.end_day
        if period.end_day != period.last_completed_day
        else None
    )

    daily = compute_daily_scores(
        participant_ids=participant_ids,
        submissions=valid_submissions,
        tz=tz,
        cycle_start=period.start_day,
        cycle_end=period.end_day,
        missing_points=-3,
        corrections=cycle_corrections,
        pending_score_day=pending_score_day,
        archive_timelines=archive_timelines,
    )

    lifecycle_transitions = collect_lifecycle_transitions(
        cycle=cycle,
        memberships=cycle_memberships,
        submissions=valid_submissions,
        events=cycle_membership_events,
        as_of=as_of,
        tz=tz,
        archive_timelines=archive_timelines,
    )

    reconciled_memberships = [
        reconcile_membership_state(
            membership=membership,
            transitions=lifecycle_transitions,
            events=cycle_membership_events,
            as_of=as_of,
            tz=tz,
        )
        for membership in cycle_memberships
    ]

    reconstructed_events = [
        event
        for event in cycle_membership_events
        if event.event_type in {"manual_inactive", "manual_reactivate"}
        and event.created_at <= as_of
    ]

    reconstructed_events.extend(
        MembershipEvent(
            event_id=f"reconstructed-{index}",
            cycle_id=cycle_id,
            participant_id=transition.participant_id,
            event_type=transition.event_type,
            effective_score_day=transition.effective_score_day,
            reason="Reconstructed automatic lifecycle transition",
            created_at=as_of,
            actor="system",
        )
        for index, transition in enumerate(lifecycle_transitions)
    )

    leaderboard = build_leaderboard(
        memberships=reconciled_memberships,
        membership_events=reconstructed_events,
        tz=tz,
        daily=daily,
        from_day=period.start_day,
        to_day=period.end_day,
        include_inactive=include_inactive,
    )

    return ReportResult(
        cycle_id=cycle.cycle_id,
        period=period,
        leaderboard=leaderboard,
        display_name_map=build_display_name_map(participant_rows)
    )

def generate_cycle_report(
        *,
        cycle_id: str,
        as_of: datetime,
        tz: ZoneInfo,
        include_inactive: bool = False,
) -> ReportResult:
    cycles = load_cycles(load_list(data_path("cycles.json")))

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

    if cycle_status(cycle, as_of, tz) == "planned":
        raise ValueError("Cycle has not started")

    reconcile_cycle_lifecycle(
        cycle=cycle,
        as_of=as_of,
        tz=tz,
    )

    memberships = load_memberships(load_list(data_path("memberships.json")))
    membership_events = load_membership_events(load_list(data_path("membership_events.json")))
    submissions = load_submissions(load_list(data_path("submissions.json")))
    corrections = load_corrections(load_list(data_path("corrections.json")))
    participant_rows = load_list(data_path("participants.json"))
    system_events = load_system_events(load_list(data_path("system_events.json")))

    return build_cycle_report(
        cycle_id=cycle_id,
        cycles=cycles,
        memberships=memberships,
        membership_events=membership_events,
        submissions=submissions,
        corrections=corrections,
        participant_rows=participant_rows,
        as_of=as_of,
        tz=tz,
        include_inactive=include_inactive,
        system_events=system_events,
    )

def render_report_csv(report: ReportResult) -> str:
    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Rank",
        "Participant ID",
        "Display Name",
        "Total Points",
    ])

    for rank, (participant_id, total_points) in enumerate(report.leaderboard, start=1):
        display_name = report.display_name_map.get(participant_id, participant_id)

        writer.writerow([
            rank,
            participant_id,
            display_name,
            total_points,
        ])

    return output.getvalue()
