from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from .scoring_time import (
    first_eligible_score_day,
    score_day_window_end,
)


ARCHIVE_EVENT_TYPES = {
    "participant_archived",
    "participant_restored",
}


def _utc(timestamp: datetime) -> datetime:
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("Archive timestamp must be timezone-aware")

    return timestamp.astimezone(timezone.utc)


@dataclass(frozen=True)
class ArchiveTransition:
    created_at: datetime
    archived: bool


@dataclass(frozen=True)
class ArchiveTimeline:
    transitions: tuple[ArchiveTransition, ...] = ()

    def is_archived_at(self, timestamp: datetime) -> bool:
        """Return archive state at the supplied timestamp."""
        timestamp = _utc(timestamp)
        archived = False

        for transition in self.transitions:
            if transition.created_at > timestamp:
                break

            archived = transition.archived

        return archived

    def is_archived_before(self, timestamp: datetime) -> bool:
        """Return archive state immediately before a timestamp."""
        timestamp = _utc(timestamp)
        archived = False

        for transition in self.transitions:
            if transition.created_at >= timestamp:
                break

            archived = transition.archived

        return archived

    def is_exempt_on(self, score_day: date, tz: ZoneInfo) -> bool:
        """Return whether archival exempts a missed score day."""
        return self.is_archived_before(
            score_day_window_end(score_day, tz)
        )

    def restoration_score_days(self, tz: ZoneInfo) -> set[date]:
        """Return score days on which restoration resets a streak."""
        return {
            first_eligible_score_day(transition.created_at, tz)
            for transition in self.transitions
            if not transition.archived
        }


def build_archive_timeline(
    participant_id: str,
    events: list[dict[str, Any]],
    as_of: datetime,
) -> ArchiveTimeline:
    """Reconstruct recorded archive transitions chronologically."""
    as_of = _utc(as_of)

    relevant_events = []

    for event in events:
        if event.get("participant_id") != participant_id:
            continue

        if event.get("event_type") not in ARCHIVE_EVENT_TYPES:
            continue

        created_at = _utc(event["created_at"])

        if created_at <= as_of:
            relevant_events.append((created_at, event["event_type"]))

    relevant_events.sort(key=lambda event: event[0])

    transitions: list[ArchiveTransition] = []
    archived = False

    for created_at, event_type in relevant_events:
        updated_archived = event_type == "participant_archived"

        if updated_archived == archived:
            continue

        transitions.append(
            ArchiveTransition(
                created_at=created_at,
                archived=updated_archived,
            )
        )

        archived = updated_archived

    return ArchiveTimeline(tuple(transitions))

def build_archive_timelines(
    participant_ids: Iterable[str],
    events: list[dict[str, Any]],
    as_of: datetime,
) -> dict[str, ArchiveTimeline]:
    """Build archive timelines for the supplied participants."""
    return {
        participant_id: build_archive_timeline(
            participant_id=participant_id,
            events=events,
            as_of=as_of,
        )
        for participant_id in participant_ids
    }

class ArchiveIntegrityError(ValueError):
    """Stored archival state contradicts historical archive events."""

def validate_archive_consistency(
    participant_rows: list[dict[str, Any]],
    events: list[dict[str, Any]],
    participant_ids: Iterable[str],
) -> None:
    """Reject inconsistent current archival state and event history."""
    relevant_ids = set(participant_ids)

    history_end = datetime.max.replace(tzinfo=timezone.utc)

    for row in participant_rows:
        participant_id = row["participant_id"]

        if participant_id not in relevant_ids:
            continue

        stored_archived = bool(row.get("archived", False))

        timeline = build_archive_timeline(
            participant_id=participant_id,
            events=events,
            as_of=history_end,
        )

        historical_archived = timeline.is_archived_at(history_end)

        if stored_archived != historical_archived:
            raise ArchiveIntegrityError(
                f"Archive history mismatch for participant "
                f"'{participant_id}': "
                f"stored archived={stored_archived}, "
                f"historical archived={historical_archived}. "
                "Review participants.json and system_events.json "
                "and verify the original archival history before "
                "correcting the records."
            )
