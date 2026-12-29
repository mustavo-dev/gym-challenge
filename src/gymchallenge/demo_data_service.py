from __future__ import annotations

import shutil

from pathlib import Path

from .data_paths import data_dir
from .storage_json import save_list


DEMO_DATA_FILES = (
    "cycles.json",
    "participants.json",
    "memberships.json",
    "submissions.json",
    "corrections.json",
    "membership_events.json",
    "system_events.json",
)


def persist_demo_dataset(
    *,
    dataset: dict[str, list[dict]],
    output_dir: str | Path,
) -> Path:
    """Persist a synthetic dataset into a new isolated directory."""

    if set(dataset) != set(DEMO_DATA_FILES):
        raise ValueError("Invalid demo dataset file collection")

    for rows in dataset.values():
        if not isinstance(rows, list) or not all(
            isinstance(row, dict) for row in rows
        ):
            raise ValueError("Invalid demo dataset records")

    requested_path = Path(output_dir).expanduser()

    if requested_path.is_symlink():
        raise ValueError("Demo output cannot be a symbolic link")

    destination = requested_path.resolve()
    runtime_data = Path(data_dir()).resolve()

    if (
        destination == runtime_data
        or destination.is_relative_to(runtime_data)
    ):
        raise ValueError(
            "Demo output cannot be inside the runtime data directory"
        )

    try:
        destination.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise ValueError(
            "Demo output directory already exists"
        ) from exc

    try:
        for filename in DEMO_DATA_FILES:
            save_list(
                str(destination / filename),
                dataset[filename],
            )
    except BaseException:
        shutil.rmtree(destination)
        raise

    return destination
