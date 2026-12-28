from dataclasses import dataclass
from datetime import date, time, timedelta

from .archive_timeline import ArchiveTimeline
from .models import MembershipEvent
from .scoring_time import(
    first_eligible_score_day,
    last_eligible_score_day,
    last_completed_score_day,
)

@dataclass(frozen=True)
class LifecycleTransition:
    participant_id: str
    event_type: str
    effective_score_day: date

def evaluate_lifecycle(
    membership,
    daily,
    cycle_start,
    cycle_end,
    as_of,
    tz,
    events: list[MembershipEvent] | None = None,
    archive_timeline: ArchiveTimeline | None = None,
):
    """
    Reconstruct automatic lifecycle transitions for a cycle membership.

    Evaluates score days chronologically using participation history,
    membership eligibility boundaries, and the supplied evaluation timestamp.

    Relevant historical manual inactivity and reactivation events are
    applied before evaluating daily participation. Manual transitions
    reset the consecutive missed-day streak.

    Automatically generated historical events are not used to determine
    new automatic transitions. Automatic transitions are reconstructed
    from the supplied participation history and manual events.

    Incomplete score days do not contribute to missed-day streaks.
    Transitions are restricted to the membership's eligible cycle period.

    Returns a chronological list of automatic lifecycle transitions
    without modifying or persisting any data.
    """
    transitions = []

    if as_of < membership.joined_at:
        return transitions

    active = True
    missed_streak = 0

    restoration_days = (
        archive_timeline.restoration_score_days(tz)
        if archive_timeline is not None
        else set()
    )

    manual_events = []

    for event in events or []:
        if (
            event.cycle_id == membership.cycle_id
            and event.participant_id == membership.participant_id
            and event.event_type in {"manual_inactive", "manual_reactivate"}
            and event.created_at <= as_of
        ):
            manual_events.append(event)

    manual_events.sort(
        key=lambda event: (
            event.effective_score_day,
            event.event_type == "manual_reactivate",
            event.created_at,
        )
    )

    event_idx = 0

    per_day = daily.get(membership.participant_id, {})

    local_as_of = as_of.astimezone(tz)

    last_completed_day = last_completed_score_day(as_of, tz)

    membership_end = cycle_end

    if membership.left_at is not None:
        membership_end = min(
            cycle_end,
            last_eligible_score_day(membership.left_at, tz),
        )

    evaluation_end = min(membership_end, last_completed_day)

    if local_as_of.time() >= time(20, 0):
        last_started_day = local_as_of.date()
    else:
        last_started_day = local_as_of.date() - timedelta(days=1)

    last_day_to_visit = min(membership_end, last_started_day)

    joined_sd = first_eligible_score_day(membership.joined_at, tz)

    d = max(joined_sd, cycle_start)

    while d <= last_day_to_visit:
        while (
            event_idx < len(manual_events)
            and manual_events[event_idx].effective_score_day <= d
        ):
            event = manual_events[event_idx]

            if event.event_type == "manual_inactive":
                active = False
            elif event.event_type == "manual_reactivate":
                active = True

            missed_streak = 0
            event_idx += 1
        if d in restoration_days:
            missed_streak = 0
        day_score = per_day.get(d)

        if day_score is not None and day_score.participated:
            if not active:
                transitions.append(
                    LifecycleTransition(
                        participant_id=membership.participant_id,
                        event_type="auto_reactivate_submission",
                        effective_score_day=d,
                    )
                )
                active = True

            missed_streak = 0

        elif (
            active
            and d <= evaluation_end
            and (
                archive_timeline is None
                or not archive_timeline.is_exempt_on(d, tz)
            )
        ):
            missed_streak += 1
            if missed_streak >= 4:
                effective_day = d + timedelta(days=1)
                if effective_day <= membership_end:
                    transitions.append(
                        LifecycleTransition(
                            participant_id=membership.participant_id,
                            event_type="auto_inactive",
                            effective_score_day=effective_day,
                        )
                    )
                    active = False

        d += timedelta(days=1)

    return transitions
