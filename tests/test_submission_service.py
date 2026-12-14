import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.submission_service import record_submission
from src.gymchallenge.submission_ops import SubmissionValidationError

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
    active=True,
)

TEST_MEMBERSHIP = Membership(
    cycle_id="c1",
    participant_id="p1",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

TEST_SUBMITTED_AT = datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN)
TEST_PATH = Path("/tmp/submissions.json")

class SubmissionServiceTest(unittest.TestCase):
    def test_records_valid_submissions(self):
        expected_row = {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": TEST_SUBMITTED_AT.isoformat(),
            "points": 3,
            "source": "manual",
        }

        with patch(
            "src.gymchallenge.submission_service.data_path",
            return_value=TEST_PATH,
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[],
        ) as mock_load_list, patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            result = record_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=TEST_SUBMITTED_AT,
                memberships=[TEST_MEMBERSHIP,],
                cycles=[TEST_CYCLE],
                tz=BERLIN,
                source="manual"
            )

        self.assertEqual(result, expected_row)
        mock_load_list.assert_called_once_with(TEST_PATH)
        mock_new_submission_id.assert_called_once_with()
        mock_append_row.assert_called_once_with(TEST_PATH, expected_row)

    def test_records_ui_submission(self):
        expected_row = {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": TEST_SUBMITTED_AT.isoformat(),
            "points": 3,
            "source": "ui",
        }

        with patch(
            "src.gymchallenge.submission_service.data_path",
            return_value=TEST_PATH,
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[],
        ) as mock_load_list, patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            result = record_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=TEST_SUBMITTED_AT,
                memberships=[TEST_MEMBERSHIP,],
                cycles=[TEST_CYCLE],
                tz=BERLIN,
                source="ui"
            )

        self.assertEqual(result, expected_row)
        mock_load_list.assert_called_once_with(TEST_PATH)
        mock_new_submission_id.assert_called_once_with()
        mock_append_row.assert_called_once_with(TEST_PATH, expected_row)

    def test_rejects_invalid_submission(self):

        with patch(
            "src.gymchallenge.submission_service.data_path",
            return_value=TEST_PATH,
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[],
        ) as mock_load_list, patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(
            SubmissionValidationError, "between -3 and 5"
            ) as context:
                record_submission(
                    cycle_id="c1",
                    participant_id="p1",
                    points=6,
                    submitted_at=TEST_SUBMITTED_AT,
                    memberships=[TEST_MEMBERSHIP,],
                    cycles=[TEST_CYCLE],
                    tz=BERLIN,
                    source="manual"
                )

        self.assertEqual(context.exception.code, "invalid_points")
        mock_load_list.assert_called_once_with(TEST_PATH)
        mock_new_submission_id.assert_not_called()
        mock_append_row.assert_not_called()

    def test_rejects_duplicate_submission(self):
        expected_row = {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": TEST_SUBMITTED_AT.isoformat(),
            "points": 3,
            "source": "manual",
        }

        existing_row = {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN).isoformat(),
            "points": 5,
            "source": "manual",
        }

        with patch(
            "src.gymchallenge.submission_service.data_path",
            return_value=TEST_PATH,
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[existing_row],
        ) as mock_load_list, patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(
            SubmissionValidationError, "already been recorded"
            ) as context:
                record_submission(
                    cycle_id="c1",
                    participant_id="p1",
                    points=3,
                    submitted_at=TEST_SUBMITTED_AT,
                    memberships=[TEST_MEMBERSHIP,],
                    cycles=[TEST_CYCLE],
                    tz=BERLIN,
                    source="manual"
                )

        self.assertEqual(context.exception.code, "duplicate_submission")
        mock_load_list.assert_called_once_with(TEST_PATH)
        mock_new_submission_id.assert_not_called()
        mock_append_row.assert_not_called()

    def test_propagates_storage_failure(self):
        expected_row = {
            "submission_id": "s1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "submitted_at": TEST_SUBMITTED_AT.isoformat(),
            "points": 3,
            "source": "manual",
        }

        with patch(
            "src.gymchallenge.submission_service.data_path",
            return_value=TEST_PATH,
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[],
        ) as mock_load_list, patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="s1",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
            side_effect=OSError("Unable to write submission"),
        ) as mock_append_row:
            with self.assertRaisesRegex(OSError, "Unable to write submission"):
                record_submission(
                    cycle_id="c1",
                    participant_id="p1",
                    points=3,
                    submitted_at=TEST_SUBMITTED_AT,
                    memberships=[TEST_MEMBERSHIP,],
                    cycles=[TEST_CYCLE],
                    tz=BERLIN,
                    source="manual"
                )

        mock_load_list.assert_called_once_with(TEST_PATH)
        mock_new_submission_id.assert_called_once_with()
        mock_append_row.assert_called_once_with(TEST_PATH, expected_row)
