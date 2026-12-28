from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from .archive_timeline import build_archive_timeline, validate_archive_consistency
from .models import Cycle, Membership
from .submission_ops import(
    filter_valid_submissions,
    validate_submission,
    SubmissionValidationError,
)
from .loaders import load_submissions, load_system_events
from .storage_json import load_list
from .storage_ops import append_row
from .data_paths import data_path
from .id_ops import new_submission_id

def record_submission(
    cycle_id: str,
    participant_id: str,
    points: int,
    submitted_at: datetime,
    memberships: list[Membership],
    cycles: list[Cycle],
    tz: ZoneInfo,
    source: str,
) -> dict:
    path = data_path("submissions.json")

    existing_submissions = load_submissions(load_list(path))

    # Validate the request before evaluating stored duplicates.
    validate_submission(
        cycle_id=cycle_id,
        participant_id=participant_id,
        points=points,
        submitted_at=submitted_at,
        memberships=memberships,
        cycles=cycles,
        submissions=[],
        tz=tz,
    )

    participant_rows = load_list(data_path("participants.json"))

    participant = next(
        (
            item for item in participant_rows
            if item["participant_id"] == participant_id
        ),
        None,
    )

    if participant is None:
        raise SubmissionValidationError(
            code="participant_not_found",
            message="Participant not found.",
        )

    if participant.get("archived", False):
        raise SubmissionValidationError(
            code="participant_archived",
            message="Archived participants cannot submit points.",
        )

    system_events = load_system_events(
        load_list(data_path("system_events.json"))
    )

    validate_archive_consistency(
        participant_rows=participant_rows,
        events=system_events,
        participant_ids={
            membership.participant_id
            for membership in memberships
            if membership.cycle_id == cycle_id
        },
    )

    relevant_submissions = [
        submission
        for submission in existing_submissions
        if submission.cycle_id == cycle_id
        and submission.participant_id == participant_id
    ]

    history_end = max(
        [submitted_at] + [
            submission.submitted_at
            for submission in relevant_submissions
        ],
        key=lambda timestamp: timestamp.astimezone(timezone.utc),
    )

    archive_timeline = build_archive_timeline(
        participant_id=participant_id,
        events=system_events,
        as_of=history_end,
    )

    if archive_timeline.is_archived_at(submitted_at):
        raise SubmissionValidationError(
            code="archived_submission_time",
            message="Participant was archived at the submission timestamp.",
        )

    cycle = next(
        cycle for cycle in cycles
        if cycle.cycle_id == cycle_id
    )

    valid_existing_submissions = filter_valid_submissions(
        submissions=relevant_submissions,
        memberships=memberships,
        cycle=cycle,
        as_of=history_end,
        tz=tz,
        archive_timelines={participant_id: archive_timeline},
    )

    # Only valid historical submissions can prevent a duplicate.
    validate_submission(
        cycle_id=cycle_id,
        participant_id=participant_id,
        points=points,
        submitted_at=submitted_at,
        memberships=memberships,
        cycles=cycles,
        submissions=valid_existing_submissions,
        tz=tz,
    )

    row = {
        "submission_id": new_submission_id(),
        "cycle_id": cycle_id,
        "participant_id": participant_id,
        "submitted_at": submitted_at.isoformat(),
        "points": points,
        "source": source,
    }

    append_row(path, row)

    return row
