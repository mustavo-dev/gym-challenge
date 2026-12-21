import unittest

from dataclasses import replace
from datetime import date, datetime
from unittest.mock import call, patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Correction, Cycle, Membership, Submission
from src.gymchallenge.report_service import(
    build_cycle_report,
    generate_cycle_report,
    render_report_csv,
    ReportPeriod,
    ReportResult,
    resolve_report_period,
)

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
     cycle_id="spring26",
     name="spring26",
     start_day=date(2026, 3, 1),
     end_day=date(2026, 3, 31),
     created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
     active=True,
)

class ReportServiceTests(unittest.TestCase):
    def test_rejects_planned_cycle(self):
        as_of = datetime(2026, 3, 1, 19, 59, tzinfo=BERLIN)

        with self.assertRaisesRegex(ValueError, "Cycle has not started"):
            resolve_report_period(
                cycle=TEST_CYCLE,
                as_of=as_of,
                tz=BERLIN,
            )

    def test_closed_cycle_returns_full_period(self):
        as_of = datetime(2026, 4, 1, 12, 00, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 31))
        self.assertEqual(result.last_completed_day, date(2026, 3, 31))

    def test_active_cycle_first_window_has_no_completed_days(self):
        as_of = datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 1))
        self.assertIsNone(result.last_completed_day)

    def test_active_cycle_first_window_after_midnight(self):
        as_of = datetime(2026, 3, 2, 00, 1, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 1))
        self.assertIsNone(result.last_completed_day)

    def test_active_cycle_during_closed_window(self):
        as_of = datetime(2026, 3, 2, 12, 00, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 1))
        self.assertEqual(result.last_completed_day, date(2026, 3, 1))

    def test_active_cycle_subsequent_open_window(self):
        as_of = datetime(2026, 3, 2, 20, 00, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 2))
        self.assertEqual(result.last_completed_day, date(2026, 3, 1))

    def test_active_cycle_final_window_after_midnight(self):
        as_of = datetime(2026, 4, 1, 00, 1, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 31))
        self.assertEqual(result.last_completed_day, date(2026, 3, 30))

    def test_active_cycle_first_window_before_noon(self):
        as_of = datetime(2026, 3, 2, 11, 59, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 1))
        self.assertIsNone(result.last_completed_day)

    def test_active_cycle_final_window_before_noon(self):
        as_of = datetime(2026, 4, 1, 11, 59, tzinfo=BERLIN)

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 31))
        self.assertEqual(result.last_completed_day, date(2026, 3, 30))

    def test_report_period_converts_utc_to_gym_timezone(self):
        as_of = datetime(2026, 3, 2, 19, 00, tzinfo=ZoneInfo("UTC"))

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 2))
        self.assertEqual(result.last_completed_day, date(2026, 3, 1))

    def test_report_period_respects_daylight_savings_time(self):
        as_of = datetime(2026, 4, 1, 10, 00, tzinfo=ZoneInfo("UTC"))

        result = resolve_report_period(
            cycle=TEST_CYCLE,
            as_of=as_of,
            tz=BERLIN,
        )

        self.assertEqual(result.start_day, date(2026, 3, 1))
        self.assertEqual(result.end_day, date(2026, 3, 31))
        self.assertEqual(result.last_completed_day, date(2026, 3, 31))

    def test_report_period_rejects_naive_timestamp(self):
        as_of = datetime(2026, 4, 1, 10, 00)

        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            resolve_report_period(
                cycle=TEST_CYCLE,
                as_of=as_of,
                tz=BERLIN,
            )

    def test_report_rejects_nonexistent_cycle(self):
        with self.assertRaisesRegex(ValueError, "Cycle not found"):
            build_cycle_report(
                cycle_id="c99",
                cycles=[TEST_CYCLE],
                memberships=[],
                membership_events=[],
                submissions=[],
                corrections=[],
                participant_rows=[],
                as_of=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                tz=BERLIN,
                include_inactive=False,
            )

    def test_report_rejects_planned_cycle(self):
        with self.assertRaisesRegex(ValueError, "Cycle has not started"):
            build_cycle_report(
                cycle_id="spring26",
                cycles=[TEST_CYCLE],
                memberships=[],
                membership_events=[],
                submissions=[],
                corrections=[],
                participant_rows=[],
                as_of=datetime(2026, 3, 1, 19, 59, tzinfo=BERLIN),
                tz=BERLIN,
                include_inactive=False,
            )

    def test_report_returns_correct_period(self):
        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[],
            membership_events=[],
            submissions=[],
            corrections=[],
            participant_rows=[],
            as_of=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(result.cycle_id, "spring26")
        self.assertEqual(result.period.start_day, date(2026, 3, 1))
        self.assertEqual(result.period.end_day, date(2026, 3, 2))
        self.assertEqual(result.period.last_completed_day, date(2026, 3, 1))
        self.assertEqual(result.leaderboard, [])

    def test_report_counts_pending_submissions_without_premature_penalties(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 2), ("p2", -3)],
        )

    def test_report_excludes_archived_participants(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": True,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 2)],
        )

    def test_report_isolates_selected_cycle(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="fall26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
            Submission(
                submission_id="s2",
                cycle_id="fall26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 20, 30, tzinfo=BERLIN),
                points=1,
                source="ui",
            ),
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 2)],
        )

    def test_report_applies_only_selected_cycle_corrections(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
        ]

        corrections = [
            Correction(
                correction_id="c1",
                cycle_id="spring26",
                participant_id="p1",
                score_day=date(2026, 3, 1),
                new_points=3,
                reason="Valid correction",
                created_at=datetime(2026, 3, 2, 20, 00, tzinfo=BERLIN),
                admin="test_admin",
            ),
            Correction(
                correction_id="c2",
                cycle_id="fall26",
                participant_id="p1",
                score_day=date(2026, 3, 1),
                new_points=-1,
                reason="Wrong cycle",
                created_at=datetime(2026, 3, 2, 20, 30, tzinfo=BERLIN),
                admin="test_admin",
            )
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=corrections,
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 8), ("p2", -3)],
        )

    def test_report_respects_include_inactive(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=False,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason="manual",
            inactive_effective_score_day=date(2026, 3, 2),
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result_without_inactive = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )
        result_with_inactive = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=True,
            )

        self.assertEqual(
            result_without_inactive.leaderboard,
            [("p1", 2)],
        )

        self.assertEqual(
            result_with_inactive.leaderboard,
            [("p1", 2), ("p2", -3)],
        )

    def test_report_excludes_future_submissions(self):
        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
            Submission(
                submission_id="s2",
                cycle_id="spring26",
                participant_id="p2",
                submitted_at=datetime(2026, 3, 2, 22, 30, tzinfo=BERLIN),
                points=5,
                source="ui",
            )
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 2), ("p2", -3)],
        )

    def test_report_generates_full_closed_cycle_leaderboard(self):
        short_cycle = replace(TEST_CYCLE, end_day=date(2026, 3, 2))

        membership1 = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership2 = Membership(
            cycle_id="spring26",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
        ]

        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Han",
                "last_name": "Solo",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            },
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[short_cycle],
            memberships=[membership1, membership2],
            membership_events=[],
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 2), ("p2", -6)],
        )

    def test_generate_cycle_report_delegates_to_build_cycle_report(self):
        as_of = datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN)
        expected_result = object()

        with patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            return_value=[],
        ) as mock_load_list, patch(
            "src.gymchallenge.report_service.build_cycle_report",
            return_value=expected_result,
        ) as mock_build:
            result = generate_cycle_report(
                cycle_id="spring26",
                as_of=as_of,
                tz=BERLIN,
                include_inactive=True,
            )

        mock_build.assert_called_once_with(
            cycle_id="spring26",
            cycles=[],
            memberships=[],
            membership_events=[],
            submissions=[],
            corrections=[],
            participant_rows=[],
            as_of=as_of,
            tz=BERLIN,
            include_inactive=True,
        )
        self.assertIs(result, expected_result)
        self.assertCountEqual(mock_load_list.call_args_list,(
            call("cycles.json"),
            call("memberships.json"),
            call("membership_events.json"),
            call("submissions.json"),
            call("corrections.json"),
            call("participants.json"),
        ))

    def test_generate_cycle_report_builds_leaderboard_from_stored_data(self):
        as_of = datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN)
        cycle_rows = [
            {
                "cycle_id": "spring26",
                "name": "spring26",
                "start_day": "2026-03-01",
                "end_day": "2026-03-31",
                "created_at": "2026-03-01T19:00:00+01:00",
                "active": True,
            }
        ]
        membership_rows = [
            {
                "cycle_id": "spring26",
                "participant_id": "p1",
                "joined_at": "2026-03-01T19:00:00+01:00",
                "active_in_cycle": True,
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }
        ]
        submission_rows = [
            {
                "submission_id": "s1",
                "cycle_id": "spring26",
                "participant_id": "p1",
                "submitted_at": "2026-03-02T21:00:00+01:00",
                "points": 5,
                "source": "ui",
            }
        ]
        participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "created_at": "2026-03-01T18:00:00+01:00",
                "active": True,
                "archived": False,
            }
        ]
        stored_data = {
            "cycles.json": cycle_rows,
            "memberships.json": membership_rows,
            "membership_events.json": [],
            "submissions.json": submission_rows,
            "corrections.json": [],
            "participants.json": participant_rows,
        }

        with patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            side_effect=lambda path: stored_data[path],
        ):
            result = generate_cycle_report(
                cycle_id="spring26",
                as_of=as_of,
                tz=BERLIN,
                include_inactive=False,
            )

        self.assertEqual(result.cycle_id, "spring26")
        self.assertEqual(result.period.start_day, date(2026, 3, 1))
        self.assertEqual(result.period.end_day, date(2026, 3, 2))
        self.assertEqual(result.period.last_completed_day, date(2026, 3, 1))
        self.assertEqual(result.leaderboard, [("p1",2)])
        self.assertEqual(result.display_name_map, {"p1": "Walker, Luke"})

    def test_render_report_csv_formats_leaderboard(self):
        report = ReportResult(
            cycle_id="spring26",
            period=ReportPeriod(
               start_day=date(2026, 3, 1),
               end_day=date(2026, 3, 2),
               last_completed_day=date(2026, 3, 1)),
            leaderboard=[("p1", 2), ("p2", -3)],
            display_name_map={"p1": "Walker, Luke", "p2": "Smith, Jane"},
        )
        expected_csv = (
            'Rank,Participant ID,Display Name,Total Points\r\n'
            '1,p1,"Walker, Luke",2\r\n'
            '2,p2,"Smith, Jane",-3\r\n'
        )
        result = render_report_csv(report)

        self.assertEqual(result, expected_csv)
