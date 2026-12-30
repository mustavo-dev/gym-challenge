from datetime import date, datetime
from zoneinfo import ZoneInfo

from .archive_timeline import validate_archive_consistency
from .models import Cycle, Membership
from .correction_ops import (
    CorrectionValidationError,
    validate_correction,
)
from .data_paths import data_path
from .loaders import load_system_events
from .participant_store import (
    ParticipantOperationError,
    validate_operational_participant,
)
from .storage_json import load_list
from .storage_ops import append_row
from .id_ops import new_correction_id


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
