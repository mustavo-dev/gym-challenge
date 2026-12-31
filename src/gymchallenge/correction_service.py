from datetime import date, datetime
from zoneinfo import ZoneInfo

from .archive_timeline import build_archive_timeline, validate_archive_consistency
from .models import Cycle, Membership
from .storage_json import load_list
from .storage_ops import append_row
from .id_ops import new_correction_id
from .data_paths import data_path
from .loaders import load_submissions, load_system_events
from .scoring_time import score_day_for_timestamp
from .submission_ops import filter_valid_submissions
from .participant_store import (
    ParticipantOperationError,
    validate_operational_participant,
)
from .correction_ops import (
    CorrectionValidationError,
    validate_correction,
)


def record_correction(
    cycle_id: str,
    participant_id: str,
    score_day: date,
    new_points: int,
    reason: str,
    created_at: datetime,
    memberships: list[Membership],
    cycles: list[Cycle],
    tz: ZoneInfo,
    admin: str,
) -> dict:
    """
    Validate and persist an administrative score correction.

    Corrections require an existing, non-archived participant
    with consistent archival history.

    Historically archive-exempt score days are not correctable
    unless a valid submission was recorded for that score day.
    Restoration does not retroactively remove archival exemptions.

    Validation occurs before generating a correction ID
    or accessing correction storage.

    Each valid correction is appended as a new record,
    preserving previous corrections for administrative auditing.

    Validation and storage exceptions propagate to the caller.
    """

    validate_correction(
        cycle_id=cycle_id,
        participant_id=participant_id,
        score_day=score_day,
        new_points=new_points,
        reason=reason,
        created_at=created_at,
        memberships=memberships,
        cycles=cycles,
        tz=tz,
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
        participant_ids=[participant_id],
    )

    try:
        validate_operational_participant(
            rows=participant_rows,
            participant_id=participant_id,
        )
    except ParticipantOperationError as exc:
        raise CorrectionValidationError(
            code=exc.code,
            message=str(exc),
        ) from exc

    archive_timeline = build_archive_timeline(
        participant_id=participant_id,
        events=system_events,
        as_of=created_at,
    )

    if archive_timeline.is_exempt_on(score_day, tz):
        submissions = load_submissions(
            load_list(data_path("submissions.json"))
        )

        relevant_submissions = [
            submission
            for submission in submissions
            if submission.cycle_id == cycle_id
            and submission.participant_id == participant_id
        ]

        cycle = next(
            cycle
            for cycle in cycles
            if cycle.cycle_id == cycle_id
        )

        valid_submissions = filter_valid_submissions(
            submissions=relevant_submissions,
            memberships=memberships,
            cycle=cycle,
            as_of=created_at,
            tz=tz,
            archive_timelines={
                participant_id: archive_timeline,
            },
        )

        has_valid_submission = any(
            score_day_for_timestamp(
                dt=submission.submitted_at,
                tz=tz,
            ) == score_day
            for submission in valid_submissions
        )

        if not has_valid_submission:
            raise CorrectionValidationError(
                code="archived_score_day",
                message=(
                    "Corrections cannot be applied to score days "
                    "exempt from scoring due to archival."
                ),
            )

    path = data_path("corrections.json")

    row = {
        "correction_id": new_correction_id(),
        "cycle_id": cycle_id,
        "participant_id": participant_id,
        "score_day": score_day.isoformat(),
        "new_points": new_points,
        "reason": reason.strip(),
        "created_at": created_at.isoformat(),
        "admin": admin,
    }

    append_row(path, row)

    return row
