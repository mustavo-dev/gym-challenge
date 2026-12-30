import unittest

from datetime import date, datetime
from pathlib import Path
from unittest.mock import call, patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.correction_service import record_correction
from src.gymchallenge.correction_ops import CorrectionValidationError

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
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

TEST_SCORE_DAY = date(2026, 3, 7)
TEST_CREATED_AT = datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN)
TEST_PATH = Path("/tmp/corrections.json")

class CorrectionServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        def load_participant_storage(path):
            filename = Path(path).name

            if filename == "participants.json":
                return [
                    {
                        "participant_id": "p1",
                        "archived": False,
                    }
                ]

            if filename == "system_events.json":
                return []

            raise AssertionError(
                f"Unexpected storage access: {filename}"
            )

        storage_patch = patch(
            "src.gymchallenge.correction_service.load_list",
            side_effect=load_participant_storage,
        )

        storage_patch.start()
        self.addCleanup(storage_patch.stop)

        self.correction_args = dict(
            cycle_id="c1",
            participant_id="p1",
            score_day=TEST_SCORE_DAY,
            new_points=3,
            reason="Incorrect points submitted",
            created_at=TEST_CREATED_AT,
            memberships=[TEST_MEMBERSHIP],
            cycles=[TEST_CYCLE],
            tz=BERLIN,
            admin="test-admin",
        )

    def test_records_valid_correction(self):
        expected_row = {
            "correction_id": "corr1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "score_day": TEST_SCORE_DAY.isoformat(),
            "new_points": 3,
            "reason": "Incorrect points submitted",
            "created_at": TEST_CREATED_AT.isoformat(),
            "admin": "test-admin"
        }

        with patch(
            "src.gymchallenge.correction_service.data_path",
            side_effect=lambda filename: (
                TEST_PATH
                if filename == "corrections.json"
                else filename
            ),
        ) as mock_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="corr1",
        ) as mock_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_append_row:
            result = record_correction(**self.correction_args)

        self.assertEqual(result, expected_row)
        self.assertEqual(
            mock_data_path.call_args_list,
            [
                call("participants.json"),
                call("system_events.json"),
                call("corrections.json"),
            ],
        )
        mock_new_correction_id.assert_called_once_with()
        mock_append_row.assert_called_once_with(TEST_PATH, expected_row)

    def test_rejects_invalid_corrections(self):
        self.correction_args["new_points"] =6

        with patch(
            "src.gymchallenge.correction_service.data_path",
            side_effect=lambda filename: (
                TEST_PATH
                if filename == "corrections.json"
                else filename
            ),
        ) as mock_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="corr1",
        ) as mock_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_append_row:
            with self.assertRaises(CorrectionValidationError) as context:
                record_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "invalid_points")
        mock_data_path.assert_not_called()
        mock_new_correction_id.assert_not_called()
        mock_append_row.assert_not_called()

    def test_allows_multiple_corrections_for_same_score_day(self):
        with patch(
            "src.gymchallenge.correction_service.data_path",
            side_effect=lambda filename: (
                TEST_PATH
                if filename == "corrections.json"
                else filename
            ),
        ) as mock_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            side_effect=["corr1", "corr2"],
        ) as mock_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_append_row:
            first_result = record_correction(**self.correction_args)
            self.correction_args["new_points"] = 5
            self.correction_args["reason"] = "Further administrative review"
            self.correction_args["created_at"] = datetime(2026, 3, 8, 13, 00, tzinfo=BERLIN)
            second_result = record_correction(**self.correction_args)

        self.assertEqual(first_result["correction_id"], "corr1")
        self.assertEqual(second_result["correction_id"], "corr2")
        self.assertEqual(first_result["new_points"], 3)
        self.assertEqual(second_result["new_points"], 5)
        self.assertEqual(first_result["score_day"], TEST_SCORE_DAY.isoformat())
        self.assertEqual(second_result["score_day"], TEST_SCORE_DAY.isoformat())
        self.assertEqual(mock_new_correction_id.call_count, 2)
        self.assertEqual(mock_append_row.call_count, 2)
        self.assertEqual(
            mock_append_row.call_args_list,
            [
                call(TEST_PATH, first_result),
                call(TEST_PATH, second_result),
            ]
        )

    def test_propagates_storage_failure(self):
        expected_row = {
            "correction_id": "corr1",
            "cycle_id": "c1",
            "participant_id": "p1",
            "score_day": TEST_SCORE_DAY.isoformat(),
            "new_points": 3,
            "reason": "Incorrect points submitted",
            "created_at": TEST_CREATED_AT.isoformat(),
            "admin": "test-admin"
        }

        with patch(
            "src.gymchallenge.correction_service.data_path",
            side_effect=lambda filename: (
                TEST_PATH
                if filename == "corrections.json"
                else filename
            ),
        ) as mock_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="corr1",
        ) as mock_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
            side_effect=OSError("Unable to write correction")
        ) as mock_append_row:
            with self.assertRaisesRegex(
                OSError, "Unable to write correction"
            ):
                record_correction(**self.correction_args)

        self.assertEqual(
            mock_data_path.call_args_list,
            [
                call("participants.json"),
                call("system_events.json"),
                call("corrections.json"),
            ],
        )
        mock_new_correction_id.assert_called_once_with()
        mock_append_row.assert_called_once_with(TEST_PATH, expected_row)
