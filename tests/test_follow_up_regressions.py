"""Targeted regression coverage for follow-up audit finding FU-009."""

import csv
import io
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.lifecycle_evaluator import evaluate_lifecycle
from src.gymchallenge.models import Cycle, Membership, MembershipEvent, Submission
from src.gymchallenge.report_service import build_cycle_report
from src.gymchallenge.scoring_engine import DailyScore, build_leaderboard
from src.main import build_parser, cmd_report
from src.ui.services.participant_admin_service import filter_participants_for_view
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
CYCLE_ID = "spring26"


def at(day, hour, minute=0):
    return datetime(2026, 3, day, hour, minute, tzinfo=BERLIN)


def member(participant_id, *, active=True, inactive_day=None):
    return Membership(
        cycle_id=CYCLE_ID,
        participant_id=participant_id,
        active_in_cycle=active,
        joined_at=at(1, 19),
        left_at=None,
        inactive_reason=None if active else "manual",
        inactive_effective_score_day=inactive_day,
    )


def cycle():
    return Cycle(
        cycle_id=CYCLE_ID,
        name="Spring 2026",
        start_day=date(2026, 3, 1),
        end_day=date(2026, 3, 31),
        created_at=at(1, 18),
    )


def participant(participant_id, first_name, last_name):
    return {
        "participant_id": participant_id,
        "first_name": first_name,
        "last_name": last_name,
        "created_at": at(1, 18).isoformat(),
        "archived": False,
    }


def manual_inactive(participant_id, *, created_at):
    return MembershipEvent(
        event_id="manual-" + participant_id,
        cycle_id=CYCLE_ID,
        participant_id=participant_id,
        event_type="manual_inactive",
        effective_score_day=date(2026, 3, 2),
        reason="Administrative inactivity",
        created_at=created_at,
        actor="test-admin",
    )


class TestFollowUpRegressions(unittest.TestCase):
    def test_participant_search_excludes_nonmatching_rows(self):
        rows = [
            {"participant_id": "p1", "display_name": "Reed, Jordan A."},
            {"participant_id": "p2", "display_name": "Morgan, Casey"},
            {"participant_id": "p3", "display_name": "Shaw, Riley"},
        ]

        self.assertEqual(
            filter_participants_for_view(rows, "mOrGaN"),
            [rows[1]],
        )
        self.assertEqual(
            filter_participants_for_view(rows, "not present"),
            [],
        )
        self.assertEqual(filter_participants_for_view(rows, ""), rows)

    def test_tied_leaderboard_totals_sort_by_participant_id(self):
        score_day = date(2026, 3, 1)
        memberships = [member("p3"), member("p2"), member("p1")]
        daily = {
            "p3": {score_day: DailyScore(points=2, participated=True)},
            "p2": {score_day: DailyScore(points=5, participated=True)},
            "p1": {score_day: DailyScore(points=2, participated=True)},
        }

        result = build_leaderboard(
            memberships=memberships,
            membership_events=[],
            daily=daily,
            from_day=score_day,
            to_day=score_day,
            tz=BERLIN,
            include_inactive=True,
        )

        self.assertEqual(result, [("p2", 5), ("p1", 2), ("p3", 2)])

    def test_automatic_inactivity_on_final_eligible_score_day(self):
        daily = {
            "p1": {
                date(2026, 3, day): DailyScore(
                    points=-3, participated=False
                )
                for day in range(1, 5)
            }
        }

        transitions = evaluate_lifecycle(
            membership=member("p1"),
            daily=daily,
            cycle_start=date(2026, 3, 1),
            cycle_end=date(2026, 3, 5),
            as_of=at(5, 12),
            tz=BERLIN,
        )

        self.assertEqual(
            [
                (event.participant_id, event.event_type,
                 event.effective_score_day)
                for event in transitions
            ],
            [("p1", "auto_inactive", date(2026, 3, 5))],
        )

    def test_historical_report_ignores_future_manual_event(self):
        report_args = {
            "cycle_id": CYCLE_ID,
            "cycles": [cycle()],
            "memberships": [member("p1")],
            "submissions": [],
            "corrections": [],
            "participant_rows": [participant("p1", "Jordan", "Reed")],
            "as_of": at(4, 12),
            "tz": BERLIN,
        }
        future_event = manual_inactive("p1", created_at=at(5, 12))

        for include_inactive in (False, True):
            with self.subTest(include_inactive=include_inactive):
                baseline = build_cycle_report(
                    **report_args,
                    membership_events=[],
                    include_inactive=include_inactive,
                )
                result = build_cycle_report(
                    **report_args,
                    membership_events=[future_event],
                    include_inactive=include_inactive,
                )

                self.assertEqual(baseline.leaderboard, [("p1", -9)])
                self.assertEqual(result.leaderboard, [("p1", -9)])
                self.assertEqual(result.period, baseline.period)

    def test_cli_default_report_excludes_inactive_participant(self):
        inactive_day = date(2026, 3, 2)
        report_builder = partial(
            build_cycle_report,
            cycles=[cycle()],
            memberships=[
                member("p1"),
                member("p2", active=False, inactive_day=inactive_day),
            ],
            membership_events=[
                manual_inactive("p2", created_at=at(2, 12))
            ],
            submissions=[
                Submission(
                    submission_id="s1",
                    cycle_id=CYCLE_ID,
                    participant_id="p1",
                    submitted_at=at(2, 21),
                    points=5,
                    source="ui",
                )
            ],
            corrections=[],
            participant_rows=[
                participant("p1", "Jordan", "Reed"),
                participant("p2", "Casey", "Morgan"),
            ],
        )

        parser = build_parser()
        as_of = at(3, 12)

        with TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "leaderboard_spring26.csv"

            # Use real report calculations and CSV rendering, but keep all
            # inputs in memory and exports in a disposable directory.
            with freeze_time(as_of, "src.main.datetime"), patch(
                "src.main._cli_timezone", return_value=BERLIN,
            ), patch(
                "src.main.generate_cycle_report", side_effect=report_builder,
            ) as generate, patch(
                "src.main.exports_path", return_value=output,
            ), redirect_stdout(io.StringIO()):
                default_args = parser.parse_args([
                    "report", "--cycle-id", CYCLE_ID,
                ])
                self.assertFalse(default_args.include_inactive)
                self.assertEqual(cmd_report(default_args), 0)
                generate.assert_called_once_with(
                    cycle_id=CYCLE_ID,
                    as_of=as_of,
                    tz=BERLIN,
                    include_inactive=False,
                )
                with output.open(newline="", encoding="utf-8") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(
                    [(row["Participant ID"], row["Total Points"])
                     for row in rows],
                    [("p1", "2")],
                )

                generate.reset_mock()
                inclusive_args = parser.parse_args([
                    "report", "--cycle-id", CYCLE_ID, "--include-inactive",
                ])
                self.assertTrue(inclusive_args.include_inactive)
                self.assertEqual(cmd_report(inclusive_args), 0)
                generate.assert_called_once_with(
                    cycle_id=CYCLE_ID,
                    as_of=as_of,
                    tz=BERLIN,
                    include_inactive=True,
                )
                with output.open(newline="", encoding="utf-8") as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(
                    [(row["Participant ID"], row["Total Points"])
                     for row in rows],
                    [("p1", "2"), ("p2", "-3")],
                )


if __name__ == "__main__":
    unittest.main()
