from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from .archive_timeline import ArchiveTimeline
from .cycle_rules import score_day_in_cycle
from .cycle_timeline import select_active_cycle
from .models import Cycle, Membership, Submission
from .scoring_time import score_day_for_timestamp
from .scoring_rules import daily_points_in_range
from .membership_ops import is_membership_eligible_at

class SubmissionValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code

def has_duplicate_submission(
        submissions: list[Submission],
        cycle_id: str,
        participant_id: str,
        score_day: date,
        tz: ZoneInfo,
) -> bool:
    for submission in submissions:
        if (submission.cycle_id == cycle_id
           and submission.participant_id == participant_id
           and score_day_for_timestamp(dt=submission.submitted_at, tz=tz) == score_day
        ):
            return True
    return False

def validate_submission_points(points: int) -> None:
    if not daily_points_in_range(points):
        raise SubmissionValidationError(
            code="invalid_points",
            message="Points must be between -3 and 5",
        )

def validate_submission(
    cycle_id: str,
    participant_id: str,
    points: int,
    submitted_at: datetime,
    memberships: list[Membership],
    cycles: list[Cycle],
    submissions: list[Submission],
    tz: ZoneInfo,
) -> date:

    validate_submission_points(points=points)

    matching_membership = next(
        (
            membership
            for membership in memberships
            if membership.cycle_id == cycle_id
            and membership.participant_id == participant_id
        ),
        None,
    )

    if matching_membership is None:
        raise SubmissionValidationError(
            code="membership_not_found",
            message="Participant is not a member of the specified cycle.",
        )

    if not is_membership_eligible_at(
        membership=matching_membership,
        timestamp=submitted_at,
    ):
        raise SubmissionValidationError(
            code="membership_ineligible",
            message="Participant is not eligible to submit at the specified timestamp.",
        )

    score_day = score_day_for_timestamp(
        dt=submitted_at,
        tz=tz,
    )

    if score_day is None:
        raise SubmissionValidationError(
            code="outside_scoring_window",
            message="Submission is outside the scoring window.",
        )

    matching_cycle = next(
        (
            cycle
            for cycle in cycles
            if cycle.cycle_id == cycle_id
        ),
        None,
    )

    if matching_cycle is None:
        raise SubmissionValidationError(
            code="cycle_not_found",
            message="Cycle not found.",
        )

    if not score_day_in_cycle(
        score_day=score_day,
        cycle_start=matching_cycle.start_day,
        cycle_end=matching_cycle.end_day,
    ):
        raise SubmissionValidationError(
            code="outside_cycle_range",
            message="Outside the cycle date range.",
        )

    active_cycle = select_active_cycle(
        cycles=cycles,
        now=submitted_at,
        tz=tz,
    )

    if active_cycle is None or active_cycle.cycle_id != cycle_id:
        raise SubmissionValidationError(
            code="outside_cycle_range",
            message="Outside the cycle date range.",
        )

    if has_duplicate_submission(
        submissions=submissions,
        cycle_id=cycle_id,
        participant_id=participant_id,
        score_day=score_day,
        tz=tz,
    ):
        raise SubmissionValidationError(
            code="duplicate_submission",
            message="A submission for this participant has already been recorded for this score day.",
        )

    return score_day

def filter_valid_submissions(
    submissions: list[Submission],
    memberships: list[Membership],
    cycle: Cycle,
    as_of: datetime,
    tz: ZoneInfo,
    archive_timelines: dict[str, ArchiveTimeline] | None = None,
) -> list[Submission]:

    if as_of.tzinfo is None or as_of.utcoffset() is None:
        raise ValueError("as_of must be timezone-aware")

    valid_submissions = []
    archive_timelines = archive_timelines or {}

    for submission in submissions:
        if submission.submitted_at.tzinfo is None or submission.submitted_at.utcoffset() is None:
            raise ValueError("submitted_at must be timezone-aware")

    sorted_submissions = sorted(
        submissions,
        key=lambda submission: submission.submitted_at.astimezone(timezone.utc),
    )

    for submission in sorted_submissions:
        if submission.submitted_at.astimezone(timezone.utc) > as_of.astimezone(timezone.utc):
            continue

        timeline = archive_timelines.get(submission.participant_id)

        if timeline is not None and timeline.is_archived_at(submission.submitted_at):
            continue

        try:
            validate_submission(
                cycle_id=submission.cycle_id,
                participant_id=submission.participant_id,
                points=submission.points,
                submitted_at=submission.submitted_at,
                memberships=memberships,
                cycles=[cycle],
                submissions=valid_submissions,
                tz=tz,
            )
        except SubmissionValidationError:
            continue

        valid_submissions.append(submission)

    return valid_submissions
