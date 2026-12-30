import unittest
from tests.helpers import submission_storage_loader

from argparse import Namespace
from datetime import date, datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from tests.helpers import freeze_time

from src.gymchallenge.models import Cycle, Membership, Submission
from src.main import cmd_submission_add

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
)

@patch("src.main.RUNTIME_TZ", ZoneInfo("Europe/Berlin"))
@patch("src.main.RUNTIME_ADMIN_NAME", "Test Admin")
class CliSubmissionTests(unittest.TestCase):
    def setUp(self) -> None:
        lifecycle_patch = patch(
            "src.main.reconcile_cycle_lifecycle",
            return_value=[],
        )
        self.mock_reconcile = lifecycle_patch.start()
        self.addCleanup(lifecycle_patch.stop)

    def test_submission_rejects_departed_participant(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T21:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "not eligible to submit"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_rejects_non_member(self):
        membership_other_cycle = Membership(
            cycle_id="c2",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T21:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_other_cycle,]
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "not a member of the specified cycle"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_rejects_before_joining(self):
        membership_future = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 6, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T21:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_future,]
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "not eligible to submit"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_accepts_eligible_participant(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T20:15:00+01:00",
        )

        fake_now = datetime(2026, 3, 9, 12, 0, tzinfo=BERLIN)

        with freeze_time(
            fake_now,
            "src.main.datetime",
        ), patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            def reconcile_after_submission(**kwargs):
                mock_append_row.assert_called_once()
                return []

            self.mock_reconcile.side_effect = reconcile_after_submission
            result = cmd_submission_add(args)

        self.assertEqual(result, 0)
        mock_append_row.assert_called_once()

        recorded_row = mock_append_row.call_args.args[1]

        self.assertEqual(recorded_row["participant_id"], "p1")
        self.assertEqual(recorded_row["cycle_id"], "c1")
        self.assertEqual(recorded_row["points"], 3)
        self.assertEqual(recorded_row["submitted_at"], args.submitted_at)
        self.assertEqual(recorded_row["source"], "manual")
        self.mock_reconcile.assert_called_once_with(
            cycle=TEST_CYCLE,
            as_of=fake_now,
            tz=BERLIN,
        )

    def test_submission_rejects_closed_window(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T12:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "scoring window"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_accepts_window_opening(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T20:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            result = cmd_submission_add(args)

        self.assertEqual(result, 0)
        mock_append_row.assert_called_once()

        recorded_row = mock_append_row.call_args.args[1]

        self.assertEqual(recorded_row["participant_id"], "p1")
        self.assertEqual(recorded_row["cycle_id"], "c1")
        self.assertEqual(recorded_row["points"], 3)
        self.assertEqual(recorded_row["submitted_at"], args.submitted_at)
        self.assertEqual(recorded_row["source"], "manual")

    def test_submission_rejects_nonexistent_cycle(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-05T20:15:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "Cycle not found"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_rejects_after_cycle(self):
        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-08T20:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_active,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "Outside the cycle date range"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_rejects_before_cycle(self):
        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 2, 27, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-02-28T21:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_active,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "Outside the cycle date range"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_accepts_final_cycle_morning(self):
        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-08T09:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_active,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            result = cmd_submission_add(args)

        self.assertEqual(result, 0)
        mock_append_row.assert_called_once()

        recorded_row = mock_append_row.call_args.args[1]

        self.assertEqual(recorded_row["participant_id"], "p1")
        self.assertEqual(recorded_row["cycle_id"], "c1")
        self.assertEqual(recorded_row["points"], 3)
        self.assertEqual(recorded_row["submitted_at"], args.submitted_at)
        self.assertEqual(recorded_row["source"], "manual")

    def test_submission_rejects_duplicate(self):
        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="3",
            submitted_at="2026-03-08T09:00:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_active,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[existing_submission],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "already been recorded"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()

    def test_submission_rejects_invalid_points(self):
        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        args = Namespace(
            cycle_id="c1",
            participant_id="p1",
            points="6",
            submitted_at="2026-03-05T20:15:00+01:00",
        )

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1"),
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.RUNTIME_TZ",
            new=BERLIN,
        ), patch(
            "src.main.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            with self.assertRaisesRegex(ValueError, "between -3 and 5"):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()
        self.mock_reconcile.assert_not_called()
