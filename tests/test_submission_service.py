import unittest

from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch, call
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.submission_service import record_submission
from src.gymchallenge.submission_ops import SubmissionValidationError


BERLIN = ZoneInfo("Europe/Berlin")


def at(day, hour=12):
    return datetime(2026, 3, day, hour, 0, tzinfo=BERLIN)


TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=at(1, 19),
)

TEST_MEMBERSHIP = Membership(
    cycle_id="c1",
    participant_id="p1",
    active_in_cycle=True,
    joined_at=at(1, 20),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

TEST_SUBMITTED_AT = at(8, 9)

TEST_PATH = Path("/tmp/submissions.json")
PARTICIPANTS_PATH = Path("/tmp/participants.json")
EVENTS_PATH = Path("/tmp/system_events.json")


def archive_event(event_type, created_at):
    return {
        "event_id": f"{event_type}-{created_at.isoformat()}",
        "event_type": event_type,
        "participant_id": "p1",
        "created_at": created_at.isoformat(),
        "reason": "Archive validation test",
        "actor": "Test Admin",
    }


class SubmissionServiceTest(unittest.TestCase):

    def setUp(self):
        self.rows = {
            TEST_PATH: [],
            PARTICIPANTS_PATH: [
                {"participant_id": "p1", "archived": False}
            ],
            EVENTS_PATH: [],
        }

        data_path_patcher = patch(
            "src.gymchallenge.submission_service.data_path",
            side_effect=lambda filename: Path("/tmp") / filename,
        )

        load_list_patcher = patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=lambda path: self.rows[path],
        )

        id_patcher = patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        )

        append_patcher = patch(
            "src.gymchallenge.submission_service.append_row",
        )

        self.mock_data_path = data_path_patcher.start()
        self.mock_load_list = load_list_patcher.start()
        self.mock_new_submission_id = id_patcher.start()
        self.mock_append_row = append_patcher.start()

        self.addCleanup(data_path_patcher.stop)
        self.addCleanup(load_list_patcher.stop)
        self.addCleanup(id_patcher.stop)
        self.addCleanup(append_patcher.stop)

    def record(self, points=3, source="manual", submitted_at=TEST_SUBMITTED_AT):
        return record_submission(
            cycle_id="c1",
            participant_id="p1",
            points=points,
            submitted_at=submitted_at,
            memberships=[TEST_MEMBERSHIP],
            cycles=[TEST_CYCLE],
            tz=BERLIN,
            source=source,
        )

    def expected_row(self, source="manual", submitted_at=TEST_SUBMITTED_AT):
        return {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": submitted_at.isoformat(),
            "points": 3,
            "source": source,
        }

    def assert_no_persistence(self):
        self.mock_new_submission_id.assert_not_called()
        self.mock_append_row.assert_not_called()

    def test_records_valid_submissions(self):
        result = self.record()

        self.assertEqual(result, self.expected_row())
        self.assertEqual(
            self.mock_load_list.call_args_list,
            [
                call(TEST_PATH),
                call(PARTICIPANTS_PATH),
                call(EVENTS_PATH),
            ],
        )
        self.mock_new_submission_id.assert_called_once_with()
        self.mock_append_row.assert_called_once_with(
            TEST_PATH, self.expected_row()
        )

    def test_records_ui_submission(self):
        result = self.record(source="ui")

        self.assertEqual(result, self.expected_row(source="ui"))
        self.mock_new_submission_id.assert_called_once_with()
        self.mock_append_row.assert_called_once_with(
            TEST_PATH, self.expected_row(source="ui")
        )

    def test_rejects_invalid_submission(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "between -3 and 5"
        ) as context:
            self.record(points=6)

        self.assertEqual(context.exception.code, "invalid_points")
        self.mock_load_list.assert_called_once_with(TEST_PATH)
        self.assert_no_persistence()

    def test_rejects_duplicate_submission(self):
        existing_row = self.expected_row(submitted_at=at(7, 21))
        existing_row["points"] = 5
        self.rows[TEST_PATH] = [existing_row]

        with self.assertRaisesRegex(
            SubmissionValidationError, "already been recorded"
        ) as context:
            self.record()

        self.assertEqual(context.exception.code, "duplicate_submission")
        self.assertEqual(
            [entry.args[0] for entry in self.mock_load_list.call_args_list],
            [
                TEST_PATH,
                TEST_PATH.parent / "participants.json",
                TEST_PATH.parent / "system_events.json",
            ],
        )
        self.assert_no_persistence()

    def test_propagates_storage_failure(self):
        self.mock_append_row.side_effect = OSError(
            "Unable to write submission"
        )

        with self.assertRaisesRegex(OSError, "Unable to write submission"):
            self.record()

        self.mock_new_submission_id.assert_called_once_with()
        self.mock_append_row.assert_called_once_with(
            TEST_PATH, self.expected_row()
        )

    def test_rejects_missing_participant(self):
        self.rows[PARTICIPANTS_PATH] = []

        with self.assertRaises(SubmissionValidationError) as context:
            self.record()

        self.assertEqual(context.exception.code, "participant_not_found")
        self.assert_no_persistence()

    def test_rejects_currently_archived_participant(self):
        self.rows[PARTICIPANTS_PATH][0]["archived"] = True

        with self.assertRaises(SubmissionValidationError) as context:
            self.record()

        self.assertEqual(context.exception.code, "participant_archived")
        self.assert_no_persistence()

    def test_rejects_submission_during_historical_archive_period(self):
        self.rows[EVENTS_PATH] = [
            archive_event("participant_archived", at(6, 15)),
            archive_event("participant_restored", at(8, 10)),
        ]

        with self.assertRaises(SubmissionValidationError) as context:
            self.record()

        self.assertEqual(
            context.exception.code,
            "archived_submission_time",
        )
        self.assert_no_persistence()

    def test_accepts_submission_after_restoration(self):
        self.rows[EVENTS_PATH] = [
            archive_event("participant_archived", at(6, 15)),
            archive_event("participant_restored", at(8, 8)),
        ]

        result = self.record()

        self.assertEqual(result, self.expected_row())
        self.mock_append_row.assert_called_once_with(
            TEST_PATH, self.expected_row()
        )

    def test_accepts_historical_submission_before_archive_period(self):
        self.rows[EVENTS_PATH] = [
            archive_event("participant_archived", at(6, 15)),
            archive_event("participant_restored", at(8, 8)),
        ]

        submitted_at = at(5, 21)
        result = self.record(submitted_at=submitted_at)

        expected = self.expected_row(submitted_at=submitted_at)
        self.assertEqual(result, expected)
        self.mock_append_row.assert_called_once_with(TEST_PATH, expected)

    def test_archived_submission_does_not_block_valid_submission(self):
        self.rows[Path("/tmp/submissions.json")] = [
            {
                "submission_id": "invalid1",
                "cycle_id": "c1",
                "participant_id": "p1",
                "submitted_at": "2026-03-07T21:00:00+01:00",
                "points": 5,
                "source": "ui",
            }
        ]

        self.rows[Path("/tmp/system_events.json")] = [
            {
                "event_id": "archive1",
                "participant_id": "p1",
                "event_type": "participant_archived",
                "created_at": "2026-03-07T20:30:00+01:00",
                "reason": "Administrative archive",
                "actor": "test-admin",
            },
            {
                "event_id": "restore1",
                "participant_id": "p1",
                "event_type": "participant_restored",
                "created_at": "2026-03-08T08:00:00+01:00",
                "reason": "Administrative restoration",
                "actor": "test-admin",
            },
        ]

        row = self.record()

        self.assertEqual(row["participant_id"], "p1")
        self.assertEqual(
            row["submitted_at"],
            TEST_SUBMITTED_AT.isoformat(),
        )

        self.rows[Path("/tmp/submissions.json")].append(row)

        with self.assertRaises(SubmissionValidationError) as exc:
            self.record()

        self.assertEqual(exc.exception.code, "duplicate_submission")

    def test_archive_history_mismatch_prevents_submission(self):
        self.rows[Path("/tmp/system_events.json")] = [
            {
                "event_id": "archive1",
                "participant_id": "p1",
                "event_type": "participant_archived",
                "created_at": "2026-03-08T10:00:00+01:00",
                "reason": "Administrative archive",
                "actor": "test-admin",
            }
        ]

        with self.assertRaisesRegex(
            ValueError,
            "Archive history mismatch for participant 'p1'",
        ):
            self.record()

        self.assert_no_persistence()
