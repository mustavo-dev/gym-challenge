from __future__ import annotations

import json
import shutil

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .archive_timeline import ARCHIVE_EVENT_TYPES
from .data_paths import data_dir
from .dataset_reset_service import RESET_DATA_FILES
from .storage_json import save_list


class ArchiveRepairError(ValueError):
    """Raised when a safe archival state repair cannot be completed."""


@dataclass(frozen=True)
class ArchiveRepairResult:
    participant_id: str
    event_id: str
    previous_archived: bool
    resulting_archived: bool
    changed: bool
    backup_dir: Path | None


def _utc(timestamp: datetime) -> datetime:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ArchiveRepairError(
            "Archive repair timestamps must be timezone-aware."
        )

    return timestamp.astimezone(timezone.utc)


def _snapshot_runtime(
    runtime: Path,
) -> dict[str, bytes | None]:
    """Capture runtime records and interrupted-write evidence."""

    originals = {}

    for filename in RESET_DATA_FILES:
        for name in (filename, f"{filename}.tmp"):
            path = runtime / name

            if path.is_symlink():
                raise ArchiveRepairError(
                    f"Runtime file cannot be a symbolic link: {name}"
                )

            if not path.exists():
                originals[name] = None
                continue

            if not path.is_file():
                raise ArchiveRepairError(
                    f"Invalid runtime file: {name}"
                )

            try:
                originals[name] = path.read_bytes()
            except OSError as exc:
                raise ArchiveRepairError(
                    f"Unable to read runtime file: {name}"
                ) from exc

    return originals


def _decode_rows(
    original: bytes | None,
    filename: str,
) -> list[dict]:
    """Decode existing records without modifying source files."""

    if original is None:
        raise ArchiveRepairError(
            f"Required runtime file is missing: {filename}"
        )

    try:
        rows = json.loads(original)
    except (ValueError, UnicodeError) as exc:
        raise ArchiveRepairError(
            f"Invalid JSON in {filename}."
        ) from exc

    if not isinstance(rows, list) or not all(
        isinstance(row, dict) for row in rows
    ):
        raise ArchiveRepairError(
            f"Expected a list of records in {filename}."
        )

    return rows


def _find_verified_archive_event(
    *,
    participant_id: str,
    event_id: str,
    events: list[dict],
    as_of: datetime,
) -> dict:
    """Identify an unambiguous, explicitly verified archival event."""

    matching_events = []

    event_id_counts = Counter(
        event["event_id"]
        for event in events
        if isinstance(event.get("event_id"), str)
    )

    for event in events:
        if event.get("participant_id") != participant_id:
            continue

        if event.get("event_type") not in ARCHIVE_EVENT_TYPES:
            continue

        recorded_id = event.get("event_id")

        if (
            not isinstance(recorded_id, str)
            or not recorded_id.strip()
            or event_id_counts[recorded_id] != 1
        ):
            raise ArchiveRepairError(
                "Missing or duplicate archival event identifier."
            )

        try:
            created_at = _utc(
                datetime.fromisoformat(event["created_at"])
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ArchiveRepairError(
                f"Invalid archival timestamp for event {recorded_id}."
            ) from exc

        if created_at > as_of:
            raise ArchiveRepairError(
                f"Future archival event detected: {recorded_id}"
            )

        matching_events.append((created_at, event))

    if not matching_events:
        raise ArchiveRepairError(
            "No recorded archival history exists for this participant."
        )

    matching_events.sort(key=lambda item: item[0])

    for previous, current in zip(
        matching_events,
        matching_events[1:],
    ):
        previous_time, previous_event = previous
        current_time, current_event = current

        if (
            previous_time == current_time
            and previous_event["event_type"]
            != current_event["event_type"]
        ):
            raise ArchiveRepairError(
                "Conflicting archival events share a creation instant."
            )

    latest_time, latest_event = matching_events[-1]

    latest_candidates = [
        event
        for timestamp, event in matching_events
        if timestamp == latest_time
    ]

    if len(latest_candidates) != 1:
        raise ArchiveRepairError(
            "Multiple archival events share the latest creation instant."
        )

    if latest_event["event_id"] != event_id:
        raise ArchiveRepairError(
            "The supplied event is not the latest archival event "
            "for this participant."
        )

    return latest_event


def _create_backup(
    *,
    runtime: Path,
    backup_dir: str | Path,
    originals: dict[str, bytes | None],
    manifest: dict,
) -> Path:
    """Preserve the complete pre-repair runtime dataset."""

    requested_backup = Path(backup_dir).expanduser()

    if requested_backup.is_symlink():
        raise ArchiveRepairError(
            "Backup destination cannot be a symbolic link."
        )

    backup = requested_backup.resolve()

    if backup == runtime or backup.is_relative_to(runtime):
        raise ArchiveRepairError(
            "Backup cannot be inside the runtime data directory."
        )

    try:
        backup.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError as exc:
        raise ArchiveRepairError(
            "Backup directory already exists."
        ) from exc
    except OSError as exc:
        raise ArchiveRepairError(
            f"Unable to create backup directory: {backup}"
        ) from exc

    try:
        for filename, original in originals.items():
            if original is not None:
                (backup / filename).write_bytes(original)

        manifest["existing_files"] = [
            filename
            for filename, original in originals.items()
            if original is not None
        ]

        manifest["absent_files"] = [
            filename
            for filename, original in originals.items()
            if original is None
        ]

        (backup / "backup-manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )

    except OSError as exc:
        shutil.rmtree(backup, ignore_errors=True)

        raise ArchiveRepairError(
            "Archive repair backup failed. "
            "No runtime records were modified."
        ) from exc

    return backup


def repair_archive_state(
    *,
    participant_id: str,
    event_id: str,
    confirmation: str,
    backup_dir: str | Path,
    created_at: datetime,
    actor: str,
) -> ArchiveRepairResult:
    """
    Repair one participant's archival flag using verified history.

    The application must be stopped before invoking this operation.
    Historical records must never be rewritten or fabricated.
    """

    if confirmation != "REPAIR":
        raise ArchiveRepairError(
            "Type REPAIR exactly to confirm archive state repair."
        )

    if not participant_id.strip():
        raise ArchiveRepairError(
            "Participant identifier is required."
        )

    if not event_id.strip():
        raise ArchiveRepairError(
            "Verified archival event identifier is required."
        )

    if not actor.strip():
        raise ArchiveRepairError(
            "Repair actor is required."
        )

    as_of = _utc(created_at)

    runtime = Path(data_dir()).resolve()

    originals = _snapshot_runtime(runtime)

    participants = _decode_rows(
        originals["participants.json"],
        "participants.json",
    )

    events = _decode_rows(
        originals["system_events.json"],
        "system_events.json",
    )

    matching_participants = [
        row
        for row in participants
        if row.get("participant_id") == participant_id
    ]

    if len(matching_participants) != 1:
        raise ArchiveRepairError(
            "Participant must exist exactly once in the dataset."
        )

    participant = matching_participants[0]

    previous_archived = participant.get("archived", False)

    if not isinstance(previous_archived, bool):
        raise ArchiveRepairError(
            "Stored archival flag must be a boolean."
        )

    verified_event = _find_verified_archive_event(
        participant_id=participant_id,
        event_id=event_id,
        events=events,
        as_of=as_of,
    )

    resulting_archived = (
        verified_event["event_type"] == "participant_archived"
    )

    if previous_archived == resulting_archived:
        return ArchiveRepairResult(
            participant_id=participant_id,
            event_id=event_id,
            previous_archived=previous_archived,
            resulting_archived=resulting_archived,
            changed=False,
            backup_dir=None,
        )

    backup = _create_backup(
        runtime=runtime,
        backup_dir=backup_dir,
        originals=originals,
        manifest={
            "operation": "archive_state_repair",
            "created_at": created_at.isoformat(),
            "actor": actor,
            "participant_id": participant_id,
            "verified_event_id": event_id,
            "previous_archived": previous_archived,
            "intended_archived": resulting_archived,
        },
    )

    try:
        if _snapshot_runtime(runtime) != originals:
            raise ArchiveRepairError(
                "Runtime records changed during repair preparation."
            )

        participant["archived"] = resulting_archived

        save_list(
            str(runtime / "participants.json"),
            participants,
        )

    except (OSError, ValueError) as exc:
        raise ArchiveRepairError(
            f"Archive state repair could not be completed. "
            f"Backup preserved at {backup}. "
            "Inspect the runtime records before retrying."
        ) from exc

    return ArchiveRepairResult(
        participant_id=participant_id,
        event_id=event_id,
        previous_archived=previous_archived,
        resulting_archived=resulting_archived,
        changed=True,
        backup_dir=backup,
    )
