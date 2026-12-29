from __future__ import annotations

import json
import os
import shutil
import tempfile

from datetime import datetime
from pathlib import Path

from .data_paths import data_dir
from .id_ops import new_system_event_id
from .storage_json import save_list


RESET_DATA_FILES = (
    "participants.json",
    "memberships.json",
    "membership_events.json",
    "submissions.json",
    "corrections.json",
    "cycles.json",
    "system_events.json",
)


class DatasetResetError(RuntimeError):
    """Raised when a dataset reset fails."""


def _restore_file(
    path: Path,
    original: bytes | None,
) -> None:
    """Restore original file contents or original file absence."""

    if original is None:
        path.unlink(missing_ok=True)
        return

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent,
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(original)

        os.replace(temporary_path, path)

    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def reset_dataset(
    *,
    confirmation: str,
    backup_dir: str | Path,
    created_at: datetime,
    actor: str,
) -> Path:
    """Back up and reset local runtime data."""

    if confirmation != "RESET":
        raise ValueError("Type RESET exactly to confirm dataset reset")

    if created_at.tzinfo is None or created_at.utcoffset() is None:
        raise ValueError("Reset timestamp must be timezone-aware")

    if not actor.strip():
        raise ValueError("Reset actor is required")

    runtime_data = Path(data_dir()).resolve()

    requested_backup = Path(backup_dir).expanduser()

    if requested_backup.is_symlink():
        raise ValueError("Backup destination cannot be a symbolic link")

    backup = requested_backup.resolve()

    if (
        backup == runtime_data
        or backup.is_relative_to(runtime_data)
    ):
        raise ValueError(
            "Backup cannot be inside the runtime data directory"
        )

    originals: dict[str, bytes | None] = {}

    for filename in RESET_DATA_FILES:
        path = runtime_data / filename

        if path.is_symlink():
            raise ValueError(f"Runtime file cannot be a symbolic link: {filename}")

        temporary_path = path.with_name(f"{filename}.tmp")

        if temporary_path.exists() or temporary_path.is_symlink():
            raise ValueError(
                f"Unresolved temporary runtime file: {temporary_path}"
            )

        if path.exists():
            if not path.is_file():
                raise ValueError(f"Invalid runtime file: {filename}")

            originals[filename] = path.read_bytes()
        else:
            originals[filename] = None

    reset_event = {
        "event_id": new_system_event_id(),
        "event_type": "dataset_reset",
        "participant_id": None,
        "reason": "Developer-authorized dataset reset",
        "created_at": created_at.isoformat(),
        "actor": actor,
    }

    try:
        backup.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError as exc:
        raise ValueError("Backup directory already exists") from exc

    try:
        for filename, original in originals.items():
            if original is not None:
                (backup / filename).write_bytes(original)

        manifest = {
            "created_at": created_at.isoformat(),
            "actor": actor,
            "existing_files": [
                filename
                for filename, original in originals.items()
                if original is not None
            ],
            "absent_files": [
                filename
                for filename, original in originals.items()
                if original is None
            ],
        }

        (backup / "backup-manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )

    except BaseException:
        shutil.rmtree(backup)
        raise

    attempted_files = []

    try:
        for filename in RESET_DATA_FILES:
            attempted_files.append(filename)

            rows = (
                [reset_event]
                if filename == "system_events.json"
                else []
            )

            save_list(
                str(runtime_data / filename),
                rows,
            )

    except BaseException as exc:
        recovery_errors = []

        for filename in reversed(attempted_files):
            path = runtime_data / filename

            try:
                _restore_file(path, originals[filename])
            except Exception as recovery_error:
                recovery_errors.append(
                    f"{filename}: {recovery_error}"
                )

            try:
                path.with_name(
                    f"{filename}.tmp"
                ).unlink(missing_ok=True)
            except Exception as cleanup_error:
                recovery_errors.append(
                    f"{filename}.tmp: {cleanup_error}"
                )

        if recovery_errors:
            raise DatasetResetError(
                f"Dataset reset failed and recovery was incomplete. "
                f"Backup preserved at {backup}. "
                f"Recovery errors: {'; '.join(recovery_errors)}"
            ) from exc

        raise DatasetResetError(
            f"Dataset reset failed. Original records restored. "
            f"Backup preserved at {backup}."
        ) from exc

    return backup
