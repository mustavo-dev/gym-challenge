import unittest
from argparse import Namespace
from datetime import date, datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch
from tests.helpers import freeze_time
from src.gymchallenge.models import Cycle, Membership, Submission
from src.main import cmd_system_apply_auto_inactive, cmd_system_apply_auto_reactivate

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="spring26",
    name="Spring 2026",
    start_day=date(2026, 3, 10),
    end_day=date(2026, 3, 30),
    created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
    active=True,
)

TEST_MEMBERSHIP = Membership(
    cycle_id="spring26",
    participant_id="walker-luke-01",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 10, 20, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

INVALID_SUBMISSION = Submission(
    submission_id="s1",
    cycle_id="spring26",
    participant_id="walker-luke-01",
    submitted_at=datetime(2026, 3, 15, 20, 30, tzinfo=BERLIN),
    points=6,
    source="ui",
)

VALID_SUBMISSION = Submission(
    submission_id="s2",
    cycle_id="spring26",
    participant_id="walker-luke-01",
    submitted_at=datetime(2026, 3, 15, 21, 00, tzinfo=BERLIN),
    points=3,
    source="ui",
)

FUTURE_SUBMISSION = Submission(
    submission_id="s3",
    cycle_id="spring26",
    participant_id="walker-luke-01",
    submitted_at=datetime(2026, 3, 16, 21, 30, tzinfo=BERLIN),
    points=5,
    source="ui",
)

FAKE_NOW = datetime(2026, 3, 16, 21, 0, tzinfo=BERLIN)

class CLILifecycleTests(unittest.TestCase):
    def test_auto_inactive_uses_valid_submissions_only(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-10",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_inactive",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_inactive_events",
        ) as mock_inactive_events:
            result = cmd_system_apply_auto_inactive(args)

        self.assertEqual(result, 0)
        mock_compute_daily_scores.assert_called_once()
        self.assertEqual(
            mock_compute_daily_scores.call_args.kwargs["submissions"],
            [VALID_SUBMISSION],
        )
        mock_save_list.assert_not_called()
        mock_inactive_events.assert_not_called()

    def test_auto_inactive_rejects_nonexistent_cycle(self):
        args = Namespace(
            cycle_id="c99",
            from_day="2026-03-10",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_inactive",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_inactive_events",
        ) as mock_inactive_events:
            with self.assertRaisesRegex(ValueError, "Cycle not found"):
                cmd_system_apply_auto_inactive(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_inactive_events.assert_not_called()

    def test_auto_inactive_rejects_range_before_cycle_start(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-09",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_inactive",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_inactive_events",
        ) as mock_inactive_events:
            with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                cmd_system_apply_auto_inactive(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_inactive_events.assert_not_called()

    def test_auto_inactive_rejects_range_after_cycle_end(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-09",
            to_day="2026-03-31",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_inactive",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_inactive_events",
        ) as mock_inactive_events:
            with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                cmd_system_apply_auto_inactive(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_inactive_events.assert_not_called()

    def test_auto_inactive_rejects_reversed_date_range(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-20",
            to_day="2026-03-15",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_inactive",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_inactive_events",
        ) as mock_inactive_events:
            with self.assertRaisesRegex(ValueError, "Invalid date range"):
                cmd_system_apply_auto_inactive(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_inactive_events.assert_not_called()

    def test_auto_reactivate_uses_valid_submissions_only(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-10",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_reactivate",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_reactivate_events",
        ) as mock_reactivate_events:
            result = cmd_system_apply_auto_reactivate(args)

        self.assertEqual(result, 0)
        mock_compute_daily_scores.assert_called_once()
        self.assertEqual(
            mock_compute_daily_scores.call_args.kwargs["submissions"],
            [VALID_SUBMISSION],
        )
        mock_save_list.assert_not_called()
        mock_reactivate_events.assert_not_called()

    def test_auto_reactivate_rejects_nonexistent_cycle(self):
        args = Namespace(
            cycle_id="c99",
            from_day="2026-03-10",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_reactivate",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_reactivate_events",
        ) as mock_reactivate_events:
            with self.assertRaisesRegex(ValueError, "Cycle not found"):
                cmd_system_apply_auto_reactivate(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_reactivate_events.assert_not_called()

    def test_auto_reactivate_rejects_range_before_cycle_start(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-09",
            to_day="2026-03-30",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_reactivate",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_reactivate_events",
        ) as mock_reactivate_events:
            with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                cmd_system_apply_auto_reactivate(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_reactivate_events.assert_not_called()

    def test_auto_reactivate_rejects_range_after_cycle_end(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-09",
            to_day="2026-03-31",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_reactivate",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_reactivate_events",
        ) as mock_reactivate_events:
            with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                cmd_system_apply_auto_reactivate(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_reactivate_events.assert_not_called()

    def test_auto_reactivate_rejects_reversed_date_range(self):
        args = Namespace(
            cycle_id="spring26",
            from_day="2026-03-20",
            to_day="2026-03-15",
        )

        with freeze_time(
            FAKE_NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.main.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.main.load_submissions",
            return_value=[
                INVALID_SUBMISSION,
                VALID_SUBMISSION,
                FUTURE_SUBMISSION,
            ],
        ), patch(
            "src.main.load_corrections",
            return_value=[],
        ), patch(
            "src.main.compute_daily_scores",
            return_value={},
        ) as mock_compute_daily_scores, patch(
            "src.main.detect_auto_reactivate",
            return_value={},
        ), patch(
            "src.main.save_list",
        ) as mock_save_list, patch(
            "src.main.append_missing_auto_reactivate_events",
        ) as mock_reactivate_events:
            with self.assertRaisesRegex(ValueError, "Invalid date range"):
                cmd_system_apply_auto_reactivate(args)

        mock_compute_daily_scores.assert_not_called()
        mock_save_list.assert_not_called()
        mock_reactivate_events.assert_not_called()
