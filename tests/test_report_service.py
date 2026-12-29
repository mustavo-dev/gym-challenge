import unittest

from dataclasses import replace
from datetime import date, datetime
from unittest.mock import call, patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Correction, Cycle, Membership, MembershipEvent, Submission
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
)

class ReportServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        lifecycle_patch = patch(
            "src.gymchallenge.report_service.reconcile_cycle_lifecycle",
            return_value=[],
        )
        self.mock_reconcile_lifecycle = lifecycle_patch.start()
        self.addCleanup(lifecycle_patch.stop)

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

        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="spring26",
                participant_id="p2",
                event_type="manual_inactive",
                effective_score_day=date(2026, 3, 2),
                reason="Administrative inactivity",
                created_at=datetime(2026, 3, 2, 12, 0, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        result_without_inactive = build_cycle_report(
            cycle_id="spring26",
            cycles=[TEST_CYCLE],
            memberships=[membership1, membership2],
            membership_events=events,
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
            membership_events=events,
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
        as_of = datetime(2026, 3, 2, 22, 0, tzinfo=BERLIN)
        expected_result = object()

        cycle_row = {
            "cycle_id": TEST_CYCLE.cycle_id,
            "name": TEST_CYCLE.name,
            "start_day": TEST_CYCLE.start_day.isoformat(),
            "end_day": TEST_CYCLE.end_day.isoformat(),
            "created_at": TEST_CYCLE.created_at.isoformat(),
        }

        def load_report_rows(path):
            if path == "cycles.json":
                return [cycle_row]

            self.mock_reconcile_lifecycle.assert_called_once_with(
                cycle=TEST_CYCLE,
                as_of=as_of,
                tz=BERLIN,
            )
            return []

        with patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            side_effect=load_report_rows,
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
            cycles=[TEST_CYCLE],
            memberships=[],
            membership_events=[],
            submissions=[],
            corrections=[],
            participant_rows=[],
            as_of=as_of,
            tz=BERLIN,
            include_inactive=True,
            system_events=[],
        )

        self.assertIs(result, expected_result)

        self.assertEqual(mock_load_list.call_args_list, [
            call("cycles.json"),
            call("memberships.json"),
            call("membership_events.json"),
            call("submissions.json"),
            call("corrections.json"),
            call("participants.json"),
            call("system_events.json"),
        ])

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
            "system_events.json": [],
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

    def test_generate_cycle_report_rejects_invalid_cycles_before_reconciliation(self):
        as_of = datetime(2026, 3, 1, 19, 0, tzinfo=BERLIN)

        cases = [
            ("unknown26", "Cycle not found"),
            ("spring26", "Cycle has not started"),
        ]

        for cycle_id, expected_error in cases:
            with self.subTest(cycle_id=cycle_id):
                self.mock_reconcile_lifecycle.reset_mock()

                with patch(
                    "src.gymchallenge.report_service.data_path",
                    return_value="/tmp/mock.json",
                ), patch(
                    "src.gymchallenge.report_service.load_list",
                    return_value=[],
                ), patch(
                    "src.gymchallenge.report_service.load_cycles",
                    return_value=[TEST_CYCLE],
                ):
                    with self.assertRaisesRegex(ValueError, expected_error):
                        generate_cycle_report(
                            cycle_id=cycle_id,
                            as_of=as_of,
                            tz=BERLIN,
                        )

                self.mock_reconcile_lifecycle.assert_not_called()

    def test_report_reconstructs_lifecycle_from_valid_submissions(self):
        cycle = replace(
            TEST_CYCLE,
            end_day=date(2026, 3, 14),
        )

        membership = Membership(
            cycle_id="spring26",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 0, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id=f"s{index}",
                cycle_id="spring26",
                participant_id="p1",
                submitted_at=datetime(
                    2026, 3, day, 21, 0, tzinfo=BERLIN
                ),
                points=points,
                source="ui",
            )
            for index, (day, points) in enumerate(
                [(6, 4), (11, 3), (12, 5)],
                start=1,
            )
        ]

        events = [
            MembershipEvent(
                event_id="stale-event",
                cycle_id="spring26",
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 2),
                reason="Incorrect historical inactivity",
                created_at=datetime(2026, 3, 2, 12, 0, tzinfo=BERLIN),
                actor="system",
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
            }
        ]

        result = build_cycle_report(
            cycle_id="spring26",
            cycles=[cycle],
            memberships=[membership],
            membership_events=events,
            submissions=submissions,
            corrections=[],
            participant_rows=participant_rows,
            as_of=datetime(2026, 3, 15, 12, 0, tzinfo=BERLIN),
            tz=BERLIN,
            include_inactive=False,
        )

        self.assertEqual(result.leaderboard, [("p1", -18)])
        self.assertTrue(membership.active_in_cycle)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].event_id, "stale-event")

    def test_report_respects_archive_and_restoration_history(self):
        membership = Membership(
            cycle_id=TEST_CYCLE.cycle_id,
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 0, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submissions = [
            Submission(
                submission_id=submission_id,
                cycle_id=TEST_CYCLE.cycle_id,
                participant_id="p1",
                submitted_at=timestamp,
                points=5,
                source="ui",
            )
            for submission_id, timestamp in [
                ("s1", datetime(2026, 3, 1, 21, 0, tzinfo=BERLIN)),
                ("s2", datetime(2026, 3, 4, 21, 0, tzinfo=BERLIN)),
                ("s3", datetime(2026, 3, 6, 21, 0, tzinfo=BERLIN)),
            ]
        ]

        system_events = [
            {
                "participant_id": "p1",
                "event_type": "participant_archived",
                "created_at": datetime(2026, 3, 4, 13, 0, tzinfo=BERLIN),
            },
            {
                "participant_id": "p1",
                "event_type": "participant_restored",
                "created_at": datetime(2026, 3, 7, 9, 0, tzinfo=BERLIN),
            },
        ]

        for include_inactive, expected in [
            (True, [("p1", -13)]),
            (False, []),
        ]:
            with self.subTest(include_inactive=include_inactive):
                result = build_cycle_report(
                    cycle_id=TEST_CYCLE.cycle_id,
                    cycles=[TEST_CYCLE],
                    memberships=[membership],
                    membership_events=[],
                    submissions=submissions,
                    corrections=[],
                    participant_rows=[
                        {
                            "participant_id": "p1",
                            "first_name": "Luke",
                            "last_name": "Walker",
                            "archived": False,
                        }
                    ],
                    as_of=datetime(2026, 3, 10, 12, 0, tzinfo=BERLIN),
                    tz=BERLIN,
                    include_inactive=include_inactive,
                    system_events=system_events,
                )

                self.assertEqual(result.leaderboard, expected)

    def test_report_respects_correction_creation_cutoff(self):
        score_day = date(2026, 3, 1)

        cycle = Cycle(
            cycle_id="c1",
            name="Test Cycle",
            start_day=score_day,
            end_day=score_day,
            created_at=datetime(
                2026, 3, 1, 12, 0, tzinfo=BERLIN
            ),
        )

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(
                2026, 3, 1, 12, 0, tzinfo=BERLIN
            ),
        )

        corrections = [
            Correction(
                correction_id=f"corr{index}",
                cycle_id="c1",
                participant_id="p1",
                score_day=score_day,
                new_points=points,
                reason="Test correction",
                created_at=timestamp,
                admin="Test Admin",
            )
            for index, (points, timestamp) in enumerate(
                [
                    (
                        4,
                        datetime(
                            2026, 3, 2, 12, 0, tzinfo=BERLIN
                        ),
                    ),
                    (
                        2,
                        datetime(
                            2026, 3, 3, 12, 0, tzinfo=BERLIN
                        ),
                    ),
                    (
                        5,
                        datetime(
                            2026, 3, 3, 13, 0, tzinfo=BERLIN
                        ),
                    ),
                ],
                start=1,
            )
        ]

        cases = [
            (datetime(2026, 3, 3, 11, 0, tzinfo=BERLIN), 4),
            (datetime(2026, 3, 3, 12, 0, tzinfo=BERLIN), 2),
            (datetime(2026, 3, 3, 13, 0, tzinfo=BERLIN), 5),
        ]

        for as_of, expected_points in cases:
            with self.subTest(as_of=as_of):
                result = build_cycle_report(
                    cycle_id="c1",
                    cycles=[cycle],
                    memberships=[membership],
                    membership_events=[],
                    submissions=[],
                    corrections=corrections,
                    participant_rows=[],
                    as_of=as_of,
                    tz=BERLIN,
                    include_inactive=True,
                )

                self.assertEqual(
                    result.leaderboard,
                    [("p1", expected_points)],
                )
