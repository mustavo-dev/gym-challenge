"""Shared participant creation and persistence."""

from datetime import datetime
from typing import Any

from .data_paths import data_path
from .participant_ops import generate_participant_id
from .storage_json import load_list, save_list


class ParticipantCreationError(ValueError):
    """A participant creation request violates validation rules."""


def _name_identity(
    first_name: str,
    last_name: str,
) -> tuple[str, str]:
    """Compare names independently of case and insignificant whitespace."""

    return (
        " ".join(first_name.split()).casefold(),
        " ".join(last_name.split()).casefold(),
    )


def record_participant(
    *,
    first_name: str,
    last_name: str,
    created_at: datetime,
) -> dict[str, Any]:
    """Validate, create, and persist a uniquely identifiable participant."""

    first_name = first_name.strip()
    last_name = last_name.strip()

    if not first_name or not last_name:
        raise ParticipantCreationError(
            "First name and last name are required."
        )

    if (
        created_at.tzinfo is None
        or created_at.utcoffset() is None
    ):
        raise ParticipantCreationError(
            "Participant creation timestamp must be timezone-aware."
        )

    path = data_path("participants.json")
    existing_rows = load_list(path)

    requested_identity = _name_identity(
        first_name,
        last_name,
    )

    for row in existing_rows:
        existing_identity = _name_identity(
            row["first_name"],
            row["last_name"],
        )

        if existing_identity == requested_identity:
            raise ParticipantCreationError(
                "A participant with this name already exists. "
                "Restore the existing participant if appropriate, "
                "or include a middle initial or another "
                "distinguishing name for a different person."
            )

    participant_id = generate_participant_id(
        first=first_name,
        last=last_name,
        existing_rows=existing_rows,
    )

    row = {
        "participant_id": participant_id,
        "first_name": first_name,
        "last_name": last_name,
        "created_at": created_at.isoformat(),
        "archived": False,
    }

    save_list(path, [*existing_rows, row])

    return row
