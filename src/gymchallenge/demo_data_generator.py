from __future__ import annotations

import random
import re

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from .participant_ops import generate_participant_id

FIRST_NAMES = [
    "John", "Jane", "Michael", "Emily", "Chris", "Sarah", "David", "Laura",
    "James", "Olivia", "Daniel", "Sophia", "Matthew", "Emma", "Andrew", "Mia",
    "Joseph", "Ava", "Ryan", "Charlotte", "Noah", "Amelia", "Ethan", "Harper",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin",
]


def generate_demo_participants(
    count: int,
    seed: int,
    created_at: datetime,
) -> list[dict]:
    """Generate deterministic synthetic participant records."""
    rng = random.Random(seed)
    rows: list[dict] = []

    for _ in range(count):
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)

        participant_id = generate_participant_id(
            first=first,
            last=last,
            existing_rows=rows,
        )

        rows.append(
            {
                "participant_id": participant_id,
                "first_name": first,
                "last_name": last,
                "created_at": created_at.isoformat(),
                "archived": False,
            }
        )

    return rows


def generate_demo_memberships(
    cycle_id: str,
    participant_rows: list[dict],
    joined_at: datetime,
) -> list[dict]:
    """Generate initial cycle memberships."""
    return [
        {
            "cycle_id": cycle_id,
            "participant_id": participant["participant_id"],
            "active_in_cycle": True,
            "joined_at": joined_at.isoformat(),
            "left_at": None,
            "inactive_reason": None,
            "inactive_effective_score_day": None,
        }
        for participant in participant_rows
    ]


def generate_demo_submissions(
    cycle_id: str,
    participant_rows: list[dict],
    from_day: date,
    to_day: date,
    seed: int,
    miss_rate: float,
    tz: ZoneInfo,
) -> list[dict]:
    """Generate deterministic submissions within scoring windows."""
    rng = random.Random(seed)
    rows: list[dict] = []

    submission_counter = 1

    for offset in range((to_day - from_day).days + 1):
        current = from_day + timedelta(days=offset)

        for participant in participant_rows:
            if rng.random() < miss_rate:
                continue

            points = rng.randint(0, 5)
            submitted_minute = rng.randint(0, 59)

            submitted_at = datetime.combine(
                current,
                time(20, submitted_minute),
                tzinfo=tz,
            )

            rows.append(
                {
                    "submission_id": f"sub_demo_{submission_counter:06d}",
                    "cycle_id": cycle_id,
                    "participant_id": participant["participant_id"],
                    "submitted_at": submitted_at.isoformat(),
                    "points": points,
                    "source": "demo",
                }
            )

            submission_counter += 1

    return rows


def generate_demo_dataset(
    *,
    cycle_id: str,
    participant_count: int,
    from_day: date,
    to_day: date,
    seed: int,
    miss_rate: float,
    tz: ZoneInfo,
) -> dict[str, list[dict]]:
    """Generate a complete synthetic dataset without performing storage operations."""

    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", cycle_id):
        raise ValueError("Invalid demo cycle ID")

    if participant_count < 1:
        raise ValueError("Participant count must be positive")

    if from_day > to_day:
        raise ValueError("Invalid demo date range")

    if not 0.0 <= miss_rate <= 1.0:
        raise ValueError("Miss rate must be between 0 and 1")

    initial_timestamp = datetime.combine(
        from_day,
        time(12, 0),
        tzinfo=tz,
    )

    cycles = [
        {
            "cycle_id": cycle_id,
            "name": f"Demo {cycle_id}",
            "start_day": from_day.isoformat(),
            "end_day": to_day.isoformat(),
            "created_at": initial_timestamp.isoformat(),
        }
    ]

    participants = generate_demo_participants(
        count=participant_count,
        seed=seed,
        created_at=initial_timestamp,
    )

    memberships = generate_demo_memberships(
        cycle_id=cycle_id,
        participant_rows=participants,
        joined_at=initial_timestamp,
    )

    submissions = generate_demo_submissions(
        cycle_id=cycle_id,
        participant_rows=participants,
        from_day=from_day,
        to_day=to_day,
        seed=seed,
        miss_rate=miss_rate,
        tz=tz,
    )

    return {
        "cycles.json": cycles,
        "participants.json": participants,
        "memberships.json": memberships,
        "submissions.json": submissions,
        "corrections.json": [],
        "membership_events.json": [],
        "system_events.json": [],
    }
