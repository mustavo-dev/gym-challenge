import os
import tempfile
import unittest
from datetime import date, datetime

from src.gymchallenge.storage_json import load_list
from src.gymchallenge.system_event_ops import(
    append_missing_auto_inactive_events,
    append_missing_lifecycle_events,
)
from src.gymchallenge.lifecycle_evaluator import LifecycleTransition


class TestSystemEventOps(unittest.TestCase):
    def test_appends_only_missing_auto_inactive_events(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "membership_events.json")

            existing = [
                {
                    "event_id": "evt_existing",
                    "cycle_id": "c1",
                    "participant_id": "p1",
                    "event_type": "auto_inactive",
                    "effective_score_day": "2026-03-06",
                    "reason": "4 consecutive missed days",
                    "created_at": "2026-03-06T12:00:00+01:00",
                    "actor": "system",
                }
            ]

            updates = {
                "p1": date(2026, 3, 6),  # duplicate
                "p2": date(2026, 3, 7),  # new
            }

            written = append_missing_auto_inactive_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                updates=updates,
                created_at=datetime.fromisoformat("2026-03-08T12:00:00+01:00"),
            )

            rows = load_list(path)

            self.assertEqual(len(written), 1)
            self.assertEqual(written[0]["participant_id"], "p2")
            self.assertEqual(written[0]["event_type"], "auto_inactive")
            self.assertEqual(written[0]["effective_score_day"], "2026-03-07")
            self.assertEqual(rows[0]["participant_id"], "p2")

    def test_appends_multiple_lifecycle_transitions_in_order(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "membership_events.json")

            existing = []

            transitions = [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 6),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 11),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 11),
                )
            ]

            written = append_missing_lifecycle_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                transitions=transitions,
                created_at=datetime.fromisoformat("2026-03-12T12:00:00+01:00"),
            )

            rows = load_list(path)

            self.assertEqual(len(written), 4)
            self.assertEqual(rows, written)
            self.assertEqual(existing, written)

            for row, transition in zip(written, transitions):
                self.assertEqual(
                    row["participant_id"],
                    transition.participant_id,
                )
                self.assertEqual(
                    row["event_type"],
                    transition.event_type,
                )
                self.assertEqual(
                    row["effective_score_day"],
                    transition.effective_score_day.isoformat(),
                )
                self.assertEqual(row["cycle_id"], "c1")
                self.assertEqual(row["actor"], "system")

    def test_repeated_lifecycle_persistence_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "membership_events.json")

            existing = []

            transitions = [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 6),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 11),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 11),
                )
            ]

            first_written = append_missing_lifecycle_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                transitions=transitions,
                created_at=datetime.fromisoformat("2026-03-12T12:00:00+01:00"),
            )

            existing = load_list(path)

            second_written = append_missing_lifecycle_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                transitions=transitions,
                created_at=datetime.fromisoformat("2026-03-13T12:00:00+01:00"),
            )

            rows = load_list(path)

            self.assertEqual(len(first_written), 4)
            self.assertEqual(second_written, [])
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows, first_written)
            self.assertEqual(existing, first_written)

    def test_appends_only_missing_lifecycle_transitions(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "membership_events.json")

            existing = []

            transitions = [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 6),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 11),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 11),
                )
            ]

            first_written = append_missing_lifecycle_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                transitions=transitions[:2],
                created_at=datetime.fromisoformat("2026-03-12T12:00:00+01:00"),
            )

            existing = load_list(path)

            second_written = append_missing_lifecycle_events(
                path=path,
                existing_rows=existing,
                cycle_id="c1",
                transitions=transitions,
                created_at=datetime.fromisoformat("2026-03-13T12:00:00+01:00"),
            )

            rows = load_list(path)

            self.assertEqual(len(first_written), 2)
            self.assertEqual(len(second_written), 2)
            self.assertEqual(len(rows), 4)
            self.assertEqual(rows, first_written + second_written)
            self.assertEqual(existing, rows)
            self.assertEqual(second_written[0]["event_type"], "auto_inactive")
            self.assertEqual(second_written[1]["event_type"], "auto_reactivate_submission")
            self.assertEqual(second_written[0]["effective_score_day"], "2026-03-11")
            self.assertEqual(second_written[1]["effective_score_day"], "2026-03-11")

if __name__ == "__main__":
    unittest.main()
