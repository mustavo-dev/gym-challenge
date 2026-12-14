from datetime import datetime
from zoneinfo import ZoneInfo

from .models import Cycle, Membership
from .submission_ops import validate_submission
from .loaders import load_submissions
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

    validate_submission(
        cycle_id=cycle_id,
        participant_id=participant_id,
        points=points,
        submitted_at=submitted_at,
        memberships=memberships,
        cycles=cycles,
        submissions=existing_submissions,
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
