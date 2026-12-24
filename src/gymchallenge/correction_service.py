from datetime import date, datetime
from zoneinfo import ZoneInfo

from .models import Cycle, Membership
from .correction_ops import validate_correction
from .data_paths import data_path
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

    Validation occurs before generating a correction ID or accessing correction storage.

    Each valid correction is appended as a new record, preserving previous corrections for
    administrative auditing.

    Returns the persisted correction as a JSON-compatible dictionary.

    Validation and stroage exceptions propagate to the caller.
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
