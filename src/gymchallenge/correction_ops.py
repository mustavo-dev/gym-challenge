from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from .cycle_rules import score_day_in_cycle
from .models import Cycle, Membership
from .scoring_rules import daily_points_in_range
from .scoring_time import(
    first_eligible_score_day,
    last_completed_score_day,
    last_eligible_score_day,
)

class CorrectionValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code

def validate_correction(
        cycle_id: str,
        participant_id: str,
        score_day: date,
        new_points: int,
        reason: str,
        created_at: datetime,
        memberships: list[Membership],
        cycles: list[Cycle],
        tz: ZoneInfo,
) -> None:
    """
    Validate an administrative score correction.

    Requirements:
    - Replacement points must be between -3 and 5, inclusive.
    - A nonblank correction reason is required.
    - The specified cycle must exist.
    - The score day must fall within the cycle date range.
    - The participant must be a member of the specified cycle.
    - The score day must fall within the participant's historical membership eligibility period.
    - The scoring window must have closed for the requested score day.
    - Timezone calculations use the configured gym timezone.

    Corrections may target historically eligible score days regardless of the participant's
    current active status.

    Raises CorrectionValidationError when a correction violates a validation rule,
    or ValueError for a timezone-naive timestamp.

    Returns None on successful validation without modifying or persisting any data.
    """
    if not reason.strip():
        raise CorrectionValidationError(
            code="reason_required",
            message="A correction reason is required."
        )

    if not daily_points_in_range(new_points):
        raise CorrectionValidationError(
            code="invalid_points",
            message="Points must be between -3 and 5."
        )

    matching_cycle = None

    for cycle in cycles:
        if cycle.cycle_id == cycle_id:
            matching_cycle = cycle
            break

    if matching_cycle is None:
        raise CorrectionValidationError(
            code="cycle_not_found",
            message="Cycle not found."
        )

    if not score_day_in_cycle(
        score_day=score_day,
        cycle_start=matching_cycle.start_day,
        cycle_end=matching_cycle.end_day,
    ):
        raise CorrectionValidationError(
            code="outside_cycle_range",
            message="Outside the cycle date range.",
        )

    matching_membership = None

    for membership in memberships:
        if membership.cycle_id == cycle_id and membership.participant_id == participant_id:
            matching_membership = membership
            break

    if matching_membership is None:
        raise CorrectionValidationError(
            code="membership_not_found",
            message="Participant is not a member of the specified cycle."
        )

    first_day = first_eligible_score_day(
        joined_at=matching_membership.joined_at,
        tz=tz,
    )

    if score_day < first_day:
        raise CorrectionValidationError(
            code="membership_ineligible",
            message="Score day is before the participant's first eligible score day."
        )

    if matching_membership.left_at is not None:
        last_day = last_eligible_score_day(
            left_at=matching_membership.left_at,
            tz=tz,
        )
        if score_day > last_day:
            raise CorrectionValidationError(
                code="membership_ineligible",
                message="Score day is after the participant's last eligible score day.",
            )

    last_completed_day = last_completed_score_day(
        as_of=created_at,
        tz=tz,
    )

    if last_completed_day < score_day:
        raise CorrectionValidationError(
            code="score_day_not_completed",
            message="Corrections may only be applied to completed score days."
        )

def correction_timestamp_utc(timestamp: datetime) -> datetime:
    """Normalize a correction timestamp for chronological comparison."""
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Correction timestamp must be timezone-aware")

    return timestamp.astimezone(timezone.utc)
