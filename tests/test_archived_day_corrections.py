"""Historical correction eligibility across archive/restoration boundaries."""

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.correction_ops import CorrectionValidationError
from src.gymchallenge.correction_service import record_correction
from src.gymchallenge.loaders import load_cycles, load_memberships
from src.gymchallenge.storage_json import load_list, save_list


BERLIN = ZoneInfo("Europe/Berlin")
FILES = (
    "cycles.json", "participants.json", "memberships.json",
    "submissions.json", "corrections.json", "membership_events.json",
    "system_events.json",
)


def at(day, hour, minute=0):
    return datetime(2026, 3, day, hour, minute, tzinfo=BERLIN)


class TestArchivedDayCorrections(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.data = root / "data"
        self.data.mkdir()

        paths = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(root),
        )
        paths.start()
        self.addCleanup(paths.stop)

        for filename in FILES:
            self.write(filename, [])

        self.write("cycles.json", [{
            "cycle_id": "spring26",
            "name": "Spring 2026",
            "start_day": "2026-03-01",
            "end_day": "2026-03-07",
            "created_at": at(1, 12).isoformat(),
        }])
        self.membership = {
            "cycle_id": "spring26",
            "participant_id": "p1",
            "active_in_cycle": True,
            "joined_at": at(1, 12).isoformat(),
            "left_at": None,
            "inactive_reason": None,
            "inactive_effective_score_day": None,
        }
        self.write("memberships.json", [self.membership])

        self.original_correction = {
            "correction_id": "original-correction",
            "cycle_id": "spring26",
            "participant_id": "p1",
            "score_day": "2026-03-01",
            "new_points": 2,
            "reason": "Valid correction before archival",
            "created_at": at(2, 13).isoformat(),
            "admin": "Test Owner",
        }
        self.write("corrections.json", [self.original_correction])
        self.set_archive(at(2, 22), at(5, 13))

    def write(self, filename, rows):
        save_list(self.data / filename, rows)

    def read(self, filename):
        return load_list(self.data / filename)

    def snapshot(self):
        return {name: (self.data / name).read_bytes() for name in FILES}

    def set_archive(self, archived_at, restored_at):
        self.write("participants.json", [{
            "participant_id": "p1",
            "first_name": "Jordan",
            "last_name": "Reed",
            "created_at": at(1, 12).isoformat(),
            "archived": restored_at is None,
        }])
        events = [{
            "event_id": "archive1",
            "event_type": "participant_archived",
            "participant_id": "p1",
            "created_at": archived_at.isoformat(),
            "reason": "Administrative archival",
            "actor": "Test Owner",
        }]
        if restored_at is not None:
            events.append({
                "event_id": "restore1",
                "event_type": "participant_restored",
                "participant_id": "p1",
                "created_at": restored_at.isoformat(),
                "reason": "Administrative restoration",
                "actor": "Test Owner",
            })
        self.write("system_events.json", events)

    def add_submission(self, timestamp, *, participant_id="p1",
                       cycle_id="spring26", points=3):
        rows = self.read("submissions.json")
        rows.append({
            "submission_id": f"s{len(rows) + 1}",
            "cycle_id": cycle_id,
            "participant_id": participant_id,
            "submitted_at": timestamp.isoformat(),
            "points": points,
            "source": "ui",
        })
        self.write("submissions.json", rows)

    def correct(self, day):
        return record_correction(
            cycle_id="spring26",
            participant_id="p1",
            score_day=date(2026, 3, day),
            new_points=5,
            reason="Historical score correction",
            created_at=at(7, 13),
            memberships=load_memberships(self.read("memberships.json")),
            cycles=load_cycles(self.read("cycles.json")),
            tz=BERLIN,
            admin="Test Owner",
        )

    def assert_rejected(self, day, code="archived_score_day"):
        before = self.snapshot()
        with patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="must-not-be-created",
        ) as new_id:
            with self.assertRaises(CorrectionValidationError) as error:
                self.correct(day)
            self.assertEqual(error.exception.code, code)
            new_id.assert_not_called()
        self.assertEqual(self.snapshot(), before)

    def assert_accepted(self, day):
        before = self.snapshot()
        previous_corrections = self.read("corrections.json")

        row = self.correct(day)

        self.assertEqual(row["score_day"], f"2026-03-{day:02d}")
        self.assertEqual(row["new_points"], 5)
        self.assertEqual(
            self.read("corrections.json"), previous_corrections + [row],
        )
        after = self.snapshot()
        for filename in FILES:
            if filename != "corrections.json":
                self.assertEqual(after[filename], before[filename], filename)
        self.assertEqual(self.read("corrections.json")[0],
                         self.original_correction)

    def test_rejects_fully_archived_day_after_restoration(self):
        self.assert_rejected(3)

    def test_rejects_archival_exempt_partial_day_without_submission(self):
        # March 2 scoring window opens at 20:00; archive at 22:00.
        self.assert_rejected(2)

    def test_rejects_submission_recorded_during_archival_as_eligibility(self):
        self.add_submission(at(2, 23))
        self.assert_rejected(2)

    def test_unrelated_submissions_do_not_establish_eligibility(self):
        self.add_submission(at(2, 21), participant_id="p2")
        self.add_submission(at(2, 21), cycle_id="other-cycle")
        self.add_submission(at(1, 21))  # Different score day.
        self.assert_rejected(2)

    def test_correction_for_valid_submission_before_archival_is_allowed(self):
        # A genuine -3 submission counts as participation.
        self.add_submission(at(2, 21), points=-3)
        self.assert_accepted(2)

    def test_eligible_historical_day_before_archival_remains_correctable(self):
        self.assert_accepted(1)

    def test_eligible_day_after_restoration_remains_correctable(self):
        self.assert_accepted(5)

    def test_currently_archived_participant_still_rejected(self):
        self.set_archive(at(2, 22), None)
        self.assert_rejected(1, code="participant_archived")

    def test_archive_exactly_at_cutoff_does_not_exempt_completed_day(self):
        self.set_archive(at(3, 12), at(5, 13))
        self.assert_accepted(2)

    def test_restoration_exactly_at_cutoff_does_not_remove_exemption(self):
        self.set_archive(at(2, 22), at(4, 12))
        self.assert_rejected(3)

    def test_restoration_before_cutoff_resumes_accountability(self):
        self.set_archive(at(2, 22), at(4, 11, 59))
        self.assert_accepted(3)

    def test_submission_before_membership_does_not_establish_eligibility(self):
        self.membership["joined_at"] = at(2, 21, 30).isoformat()
        self.write("memberships.json", [self.membership])
        self.write("corrections.json", [])
        self.add_submission(at(2, 21))
        self.assert_rejected(2)


if __name__ == "__main__":
    unittest.main()
