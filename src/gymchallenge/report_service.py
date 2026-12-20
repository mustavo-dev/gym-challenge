from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .models import Cycle
from .cycle_timeline import cycle_status
from .scoring_time import score_day_for_timestamp
from .scoring_engine import compute_daily_scores, build_leaderboard
from .submission_ops import filter_valid_submissions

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

    current_score_day = score_day_for_timestamp(
        dt=as_of,
        tz=tz,
    )

    if current_score_day is None:
        report_end_day = as_of.astimezone(tz).date() - timedelta(days=1)
        last_completed_day = report_end_day
    else:
        report_end_day = current_score_day
        last_completed_day = report_end_day - timedelta(days=1)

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
) -> ReportResult:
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

    archived_participant_ids = {
        row["participant_id"]
        for row in participant_rows
        if row.get("archived", False)
    }

    cycle_memberships = [
        m for m in memberships
        if m.cycle_id == cycle_id
        and m.participant_id not in archived_participant_ids
    ]

    cycle_membership_events = [
        e for e in membership_events
        if e.cycle_id == cycle_id
    ]

    cycle_corrections = [
        c for c in corrections
        if c.cycle_id == cycle_id
    ]

    participant_ids = sorted({
        m.participant_id
        for m in cycle_memberships
    })

    valid_submissions = filter_valid_submissions(
        submissions=submissions,
        memberships=cycle_memberships,
        cycle=cycle,
        as_of=as_of,
        tz=tz,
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
    )

    leaderboard = build_leaderboard(
        memberships=cycle_memberships,
        membership_events=cycle_membership_events,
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
    )
