import unittest

from argparse import Namespace
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch
from src.gymchallenge.models import Membership
from src.main import cmd_submission_add

BERLIN = ZoneInfo("Europe/Berlin")

class CliSubmissionTests(unittest.TestCase):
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
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.append_row",
        ) as mock_append_row:
            with self.assertRaises(ValueError):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()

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
            "src.main.load_memberships",
            return_value=[membership_other_cycle,]
            ), patch(
            "src.main.append_row",
            ) as mock_append_row:
            with self.assertRaises(ValueError):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()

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
            "src.main.load_memberships",
            return_value=[membership_future,]
        ), patch(
            "src.main.append_row",
        ) as mock_append_row:
            with self.assertRaises(ValueError):
                cmd_submission_add(args)

        mock_append_row.assert_not_called()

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

        with patch(
            "src.main.load_list",
            return_value=[],
        ), patch(
            "src.main.load_memberships",
            return_value=[membership_departed,]
        ), patch(
            "src.main.append_row",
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