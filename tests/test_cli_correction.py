import unittest

from argparse import Namespace
from datetime import date, datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from tests.helpers import freeze_time

from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.correction_ops import CorrectionValidationError
from src.main import cmd_correction_add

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

TEST_SCORE_DAY = date(2026, 3, 7)
TEST_CREATED_AT = datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN)
TEST_ADMIN = "test-admin"

class CliCorrectionTests(unittest.TestCase):
    def setUp(self) -> None:
            self.args = Namespace(
                  cycle_id=" c1 ",
                  participant_id=" p1 ",
                  score_day="2026-03-07",
                  points="3",
                  reason=" Incorrect points submitted ",
            )

    def test_correction_add_delegates_to_service(self):
        expected_row = {
            "correction_id": "corr1",
            "score_day": TEST_SCORE_DAY.isoformat(),
        }

        with freeze_time(
            TEST_CREATED_AT,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            new=TEST_ADMIN,
        ), patch(
            "src.main.data_path",
            side_effect= lambda name: name,
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.record_correction",
            return_value=expected_row,
        ) as mock_record_correction, patch(
            "src.main.append_row",
        ) as mock_append_row:
            result = cmd_correction_add(self.args)

        self.assertEqual(result, 0)
        mock_record_correction.assert_called_once_with(
             cycle_id="c1",
             participant_id="p1",
             score_day=TEST_SCORE_DAY,
             new_points=3,
             reason="Incorrect points submitted",
             created_at=TEST_CREATED_AT,
             memberships=[TEST_MEMBERSHIP],
             cycles=[TEST_CYCLE],
             tz=BERLIN,
             admin=TEST_ADMIN,
        )
        mock_append_row.assert_not_called()

    def test_correction_add_propagates_validation_error(self):
        expected_error = CorrectionValidationError(
              code="score_day_not_completed",
              message="Corrections may only be applied to completed score days.",
        )

        with freeze_time(
            TEST_CREATED_AT,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            new=TEST_ADMIN,
        ), patch(
            "src.main.data_path",
            side_effect= lambda name: name,
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.record_correction",
            side_effect=expected_error,
        ) as mock_record_correction, patch(
            "src.main.append_row",
        ) as mock_append_row:
            with self.assertRaises(CorrectionValidationError) as context:
                cmd_correction_add(self.args)

        self.assertIs(context.exception, expected_error)
        self.assertEqual(context.exception.code, "score_day_not_completed")
        mock_record_correction.assert_called_once()
        mock_append_row.assert_not_called()

    def test_correction_add_rejects_open_score_day(self):
        fake_now = datetime(2026, 3, 8, 11, 59, tzinfo=BERLIN)

        with freeze_time(
            fake_now,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            new=TEST_ADMIN,
        ), patch(
            "src.main.data_path",
            side_effect= lambda name: name,
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.append_row",
        ) as mock_append_row, patch(
             "src.gymchallenge.correction_service.data_path",
             return_value="corrections.json",
        ) as mock_service_data_path, patch(
             "src.gymchallenge.correction_service.new_correction_id",
             return_value="corr1",
        ) as mock_new_correction_id, patch(
             "src.gymchallenge.correction_service.append_row",
        ) as mock_service_append_row:
             with self.assertRaises(CorrectionValidationError) as context:
                  cmd_correction_add(self.args)

        self.assertEqual(context.exception.code, "score_day_not_completed")
        mock_append_row.assert_not_called()
        mock_service_data_path.assert_not_called()
        mock_new_correction_id.assert_not_called()
        mock_service_append_row.assert_not_called()
