from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Dict, List
from zoneinfo import ZoneInfo
from dataclasses import dataclass

from .archive_timeline import ArchiveTimeline
from .correction_ops import correction_timestamp_utc
from .models import Submission, Membership, Correction, MembershipEvent
from .scoring_time import(
    first_eligible_score_day,
    last_completed_score_day,
    last_eligible_score_day,
    score_day_for_timestamp,
)
from .cycle_rules import score_day_in_cycle
from .membership_timeline import build_active_day_map

@dataclass(frozen=True)
class DailyScore:
    points: int
    participated: bool
    corrected: bool = False

def _date_range(start: date, end: date) -> List[date]:
    days = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def compute_daily_scores(
    participant_ids: List[str],
    submissions: List[Submission],
    tz: ZoneInfo,
    cycle_start: date,
    cycle_end: date,
    missing_points: int,
    corrections: List[Correction] | None = None,
    pending_score_day: date | None = None,
    archive_timelines: dict[str, ArchiveTimeline] | None = None,
) -> Dict[str, Dict[date, DailyScore]]:
    """Build daily scores while preserving participation and correction state."""
    score_days = _date_range(cycle_start, cycle_end)

    archive_timelines = archive_timelines or {}
    result: Dict[str, Dict[date, DailyScore]] = {}

    # Initialize each score day with its applicable base points.
    for pid in participant_ids:
        result[pid] = {}
        timeline = archive_timelines.get(pid)

        for score_day in score_days:
            archive_exempt = (
                timeline is not None
                and timeline.is_exempt_on(score_day, tz)
            )

            if score_day == pending_score_day or archive_exempt:
                points = 0
            else:
                points = missing_points

            result[pid][score_day] = DailyScore(
                points=points,
                participated=False,
            )

    # Overlay the earliest valid submission for each participant
    # and score day.
    submissions_sorted = sorted(
        submissions,
        key=lambda submission: submission.submitted_at,
    )

    seen: set[tuple[str, date]] = set()

    for submission in submissions_sorted:
        if submission.participant_id not in result:
            continue

        score_day = score_day_for_timestamp(
            submission.submitted_at,
            tz,
        )

        if score_day is None:
            continue

        if not score_day_in_cycle(
            score_day,
            cycle_start,
            cycle_end,
        ):
            continue

        key = (submission.participant_id, score_day)

        if key in seen:
            continue

        result[submission.participant_id][score_day] = DailyScore(
            points=submission.points,
            participated=True,
        )

        seen.add(key)

    # Apply corrections independently of participation.
    # Chronological precedence is based on actual creation instants.
    # Stable sorting preserves append order for identical timestamps.
    if corrections:
        corrections_sorted = sorted(
            corrections,
            key=lambda correction: correction_timestamp_utc(
                correction.created_at
            ),
        )

        for correction in corrections_sorted:
            if correction.participant_id not in result:
                continue

            if not score_day_in_cycle(
                correction.score_day,
                cycle_start,
                cycle_end,
            ):
                continue

            existing = result[correction.participant_id].get(
                correction.score_day
            )

            result[correction.participant_id][
                correction.score_day
            ] = DailyScore(
                points=correction.new_points,
                participated=(
                    existing.participated
                    if existing is not None
                    else False
                ),
                corrected=True,
            )

    return result

def detect_auto_inactive(
    daily: Dict[str, Dict[date, DailyScore]],
    cycle_start: date,
    cycle_end: date,
    as_of: datetime,
    tz: ZoneInfo,
    streak_required: int = 4,
) -> Dict[str, date]:
    """
    Return mapping of participant_id -> inactive_effective_score_day.
    A participant becomes inactive after `streak_required` consecutive days with participated=False.
    Inactivity becomes effective the next score day (the day after the streak completes).
    """
    updates: Dict[str, date] = {}

    last_completed_day = last_completed_score_day(as_of, tz)

    evaluation_end = min(cycle_end, last_completed_day)

    score_days = _date_range(cycle_start, evaluation_end)

    for pid, per_day in daily.items():
        streak = 0

        for d in score_days:
            # If the day is missing from the dict, treat as not participated
            day_score = per_day.get(d, DailyScore(points=0, participated=False))

            if day_score.participated:
                streak = 0
                continue

            streak += 1

            if streak >= streak_required:
                effective_day = d + timedelta(days=1)
                if effective_day <= cycle_end:
                    updates[pid] = effective_day
                break  # stop scanning this participant after first trigger

    return updates

def apply_auto_inactive(
    memberships: List[Membership],
    updates: Dict[str, date],
) -> List[Membership]:
    """Apply auto-inactive updates to memberships (pure; returns a new list)."""
    new_list: List[Membership] = []

    for m in memberships:
        if m.participant_id in updates:
            new_list.append(
                Membership(
                    cycle_id=m.cycle_id,
                    participant_id=m.participant_id,
                    active_in_cycle=False,
                    joined_at=m.joined_at,
                    left_at=m.left_at,
                    inactive_reason="auto",
                    inactive_effective_score_day=updates[m.participant_id],
                )
            )
        else:
            new_list.append(m)

    return new_list


def reactivate_member(
    memberships: List[Membership],
    participant_id: str,
    effective_day: date,
    reason: str,
) -> List[Membership]:
    """Reactivate a member (pure; returns a new list). Reason is required."""
    if not reason.strip():
        raise ValueError("reason is required")

    new_list: List[Membership] = []
    for m in memberships:
        if m.participant_id == participant_id:
            new_list.append(
                Membership(
                    cycle_id=m.cycle_id,
                    participant_id=m.participant_id,
                    active_in_cycle=True,
                    joined_at=m.joined_at,
                    left_at=m.left_at,
                    inactive_reason=m.inactive_reason,  # keep historical reason
                    inactive_effective_score_day=None,  # no longer currently inactive
                )
            )
        else:
            new_list.append(m)

    return new_list

def build_leaderboard(
    memberships: List[Membership],
    membership_events: List[MembershipEvent],
    daily: Dict[str, Dict[date, DailyScore]],
    from_day: date,
    to_day: date,
    tz: ZoneInfo,
    include_inactive: bool = True,
) -> List[tuple[str, int]]:
    """
    Build a leaderboard using historical membership eligibility,
    lifecycle state, participation, and administrative corrections.

    Rules:
    - Exclude currently inactive members when include_inactive is False.
    - Exclude score days outside historical membership eligibility.
    - Count daily points for eligible active score days.
    - Count explicit corrections for eligible inactive score days.
    - Uncorrected inactive score days contribute zero points.
    - Corrections do not establish participation or reactivation.
    - Sort by total points descending, then participant ID ascending.
    """
    included: List[Membership] = []

    for membership in memberships:
        if not include_inactive and not membership.active_in_cycle:
            continue

        included.append(membership)

    results: List[tuple[str, int]] = []

    for membership in included:
        pid = membership.participant_id
        per_day = daily.get(pid, {})

        member_events = [
            event
            for event in membership_events
            if event.cycle_id == membership.cycle_id
            and event.participant_id == pid
        ]

        synthetic_member_events = list(member_events)

        if (
            not membership.active_in_cycle
            and membership.inactive_effective_score_day is not None
        ):
            score_day = max(
                from_day,
                membership.inactive_effective_score_day,
            )

            reactivation_day = None

            while score_day <= to_day:
                day_score = per_day.get(score_day)

                if day_score is not None and day_score.participated:
                    reactivation_day = score_day
                    break

                score_day += timedelta(days=1)

            if reactivation_day is not None:
                synthetic_member_events.append(
                    MembershipEvent(
                        event_id="synthetic-auto-reactivate",
                        cycle_id=membership.cycle_id,
                        participant_id=pid,
                        event_type="auto_reactivate_submission",
                        effective_score_day=reactivation_day,
                        reason="valid submission reactivated member",
                        created_at=membership.joined_at,
                        actor="system",
                    )
                )

        active_map = build_active_day_map(
            membership=membership,
            events=synthetic_member_events,
            from_day=from_day,
            to_day=to_day,
            tz=tz,
        )

        # Historical eligibility is separate from active/inactive state.
        first_day = max(
            from_day,
            first_eligible_score_day(
                membership.joined_at,
                tz,
            ),
        )

        last_day = to_day

        if membership.left_at is not None:
            last_day = min(
                to_day,
                last_eligible_score_day(
                    membership.left_at,
                    tz,
                ),
            )

        total = 0
        score_day = first_day

        while score_day <= last_day:
            day_score = per_day.get(score_day)

            if day_score is not None:
                if (
                    active_map.get(score_day, False)
                    or day_score.corrected
                ):
                    total += day_score.points

            score_day += timedelta(days=1)

        results.append((pid, total))

    results.sort(key=lambda result: (-result[1], result[0]))

    return results
