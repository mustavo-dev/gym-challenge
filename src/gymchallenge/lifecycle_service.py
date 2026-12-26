from datetime import datetime
from dataclasses import replace
from zoneinfo import ZoneInfo

from .models import Cycle, Membership, Submission, MembershipEvent
from .lifecycle_evaluator import LifecycleTransition, evaluate_lifecycle
from .submission_ops import filter_valid_submissions
from .scoring_engine import apply_auto_inactive, compute_daily_scores, reactivate_member

def collect_lifecycle_transitions(
    cycle: Cycle,
    memberships: list[Membership],
    submissions: list[Submission],
    events: list[MembershipEvent],
    as_of: datetime,
    tz: ZoneInfo,
) -> list[LifecycleTransition]:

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
    )

    daily = compute_daily_scores(
        participant_ids=participant_ids,
        submissions=valid_submissions,
        tz=tz,
        cycle_start=cycle.start_day,
        cycle_end=cycle.end_day,
        missing_points=-3,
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

    updated_membership = membership

    combined_transitions = list(transitions)

    for event in events:
        if (
            event.cycle_id == membership.cycle_id
            and event.participant_id == membership.participant_id
            and event.event_type in {"manual_inactive", "manual_reactivate"}
            and event.created_at <= as_of
        ):
            combined_transitions.append(
                LifecycleTransition(
                    participant_id=event.participant_id,
                    event_type=event.event_type,
                    effective_score_day=event.effective_score_day
                )
            )

    combined_transitions.sort(
        key=lambda transition: transition.effective_score_day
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
