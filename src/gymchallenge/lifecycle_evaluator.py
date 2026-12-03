from dataclasses import dataclass
from datetime import date, time, timedelta
from .scoring_time import(
    first_eligible_score_day,
    last_eligible_score_day,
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
):
    transitions = []

    if as_of < membership.joined_at:
        return transitions

    active = True
    missed_streak = 0

    per_day = daily.get(membership.participant_id, {})

    local_as_of = as_of.astimezone(tz)

    if local_as_of.time() < time(12, 0):
        last_completed_day = local_as_of.date() - timedelta(days=2)
    else:
        last_completed_day = local_as_of.date() - timedelta(days=1)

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

        elif active and d <= evaluation_end:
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