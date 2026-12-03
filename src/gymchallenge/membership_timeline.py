from __future__ import annotations

from datetime import date, timedelta

from zoneinfo import ZoneInfo

from .models import Membership, MembershipEvent
from .scoring_time import(
    first_eligible_score_day,
    last_eligible_score_day,
)


INACTIVE_EVENT_TYPES = {"auto_inactive", "manual_inactive"}
ACTIVE_EVENT_TYPES = {"manual_reactivate", "auto_reactivate_submission"}

def _event_priority(event_type: str) -> int:
    """Inactive transitions apply first; reactivation can win later on the same day."""
    if event_type in INACTIVE_EVENT_TYPES:
        return 0
    if event_type in ACTIVE_EVENT_TYPES:
        return 1
    return 0

def build_active_day_map(
    membership: Membership,
    events: list[MembershipEvent],
    from_day: date,
    to_day: date,
    tz: ZoneInfo,
) -> dict[date, bool]:
    """
    Return a mapping of score_day -> whether the member is active on that day.

    Rules:
    - Member becomes eligible starting on their first eligible score day.
    - Member stops being eligible after their last eligible score day.
    - Inactive events make them inactive on/after effective_score_day.
    - Reactivate events make them active on/after effective_score_day.
    """
    joined_sd = first_eligible_score_day(membership.joined_at, tz)

    left_sd = None
    if membership.left_at is not None:
        left_sd = last_eligible_score_day(membership.left_at, tz)

    synthetic_events = list(events)

    if (
        membership.inactive_effective_score_day is not None
        and not membership.active_in_cycle
    ):
        synthetic_events.append(
            MembershipEvent(
                event_id="synthetic-membership-inactive",
                cycle_id=membership.cycle_id,
                participant_id=membership.participant_id,
                event_type="auto_inactive",
                effective_score_day=membership.inactive_effective_score_day,
                reason=membership.inactive_reason or "membership row inactive state",
                created_at=membership.joined_at,
                actor="system",
            )
        )

    relevant_events = sorted(
       synthetic_events,
        key=lambda e: (
            e.effective_score_day,
            _event_priority(e.event_type),
            e.created_at,
        ),
    )

    result: dict[date, bool] = {}
    current_active = True
    event_idx = 0
    d = from_day

    while d <= to_day:
        if d < joined_sd:
            result[d] = False
            d += timedelta(days=1)
            continue

        if left_sd is not None and d > left_sd:
            result[d] = False
            d += timedelta(days=1)
            continue

        while (
            event_idx < len(relevant_events)
            and relevant_events[event_idx].effective_score_day <= d
        ):
            evt = relevant_events[event_idx]
            if evt.event_type in INACTIVE_EVENT_TYPES:
                current_active = False
            elif evt.event_type in ACTIVE_EVENT_TYPES:
                current_active = True
            event_idx += 1

        result[d] = current_active
        d += timedelta(days=1)

    return result
