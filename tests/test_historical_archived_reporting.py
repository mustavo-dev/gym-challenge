import tempfile
import unittest

from dataclasses import replace
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import (
    Cycle,
    Membership,
    Submission,
    Correction,
)
from src.gymchallenge.report_service import (
    build_cycle_report,
    render_report_csv,
)
from src.gymchallenge.storage_json import save_list
from src.ui.app import create_app
from src.ui.services.participant_admin_service import (
    get_participant_choices,
)


BERLIN = ZoneInfo("Europe/Berlin")


def at(day, hour=12, minute=0):
    return datetime(
        2026,
        3,
        day,
        hour,
        minute,
        tzinfo=BERLIN,
    )


class TestHistoricalArchivedReporting(unittest.TestCase):

    def setUp(self):
        self.cycle = Cycle(
            cycle_id="spring26",
            name="Spring 2026",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 3),
            created_at=at(1),
        )

        self.memberships = [
            Membership(
                cycle_id="spring26",
                participant_id=participant_id,
                active_in_cycle=True,
                joined_at=at(1),
                left_at=None,
            )
            for participant_id in ("p1", "p2")
        ]

        self.participants = [
            {
                "participant_id": "p1",
                "first_name": "John",
                "last_name": "Smith",
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Jane",
                "last_name": "Smith",
                "archived": False,
            },
        ]

        self.submissions = [
            Submission(
                submission_id=f"{participant_id}-{day}",
                cycle_id="spring26",
                participant_id=participant_id,
                submitted_at=at(day, 21),
                points=points,
                source="ui",
            )
            for participant_id, points in (
                ("p1", 5),
                ("p2", 2),
            )
            for day in (1, 2, 3)
        ]

    def event(self, event_type, timestamp):
        return {
            "event_id": event_type,
            "event_type": event_type,
            "participant_id": "p1",
            "created_at": timestamp,
            "reason": "Historical reporting verification",
            "actor": "Test Owner",
        }

    def archive(self, timestamp):
        self.participants[0]["archived"] = True

        return self.event(
            "participant_archived",
            timestamp,
        )

    def restore(self, timestamp):
        self.participants[0]["archived"] = False

        return self.event(
            "participant_restored",
            timestamp,
        )

    def report(self, **overrides):
        arguments = {
            "cycle_id": "spring26",
            "cycles": [self.cycle],
            "memberships": self.memberships,
            "membership_events": [],
            "submissions": self.submissions,
            "corrections": [],
            "participant_rows": self.participants,
            "as_of": at(5),
            "tz": BERLIN,
            "include_inactive": True,
            "system_events": [],
        }

        arguments.update(overrides)

        return build_cycle_report(**arguments)

    def test_completed_report_unchanged_after_archival(self):
        original = self.report()

        archive_event = self.archive(at(6))

        historical = self.report(
            as_of=at(7),
            system_events=[archive_event],
        )

        self.assertEqual(
            original.leaderboard,
            [("p1", 15), ("p2", 6)],
        )

        self.assertEqual(
            historical.leaderboard,
            original.leaderboard,
        )

        self.assertEqual(
            render_report_csv(historical),
            render_report_csv(original),
        )

    def test_default_completed_report_includes_archived_active_member(self):
        archive_event = self.archive(at(5))

        result = self.report(
            as_of=at(6),
            include_inactive=False,
            system_events=[archive_event],
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 15), ("p2", 6)],
        )

    def test_active_report_excludes_archived_member(self):
        archive_event = self.archive(at(2, 14))

        for include_inactive in (False, True):
            with self.subTest(
                include_inactive=include_inactive
            ):
                result = self.report(
                    as_of=at(3, 22),
                    include_inactive=include_inactive,
                    system_events=[archive_event],
                )

                self.assertEqual(
                    result.leaderboard,
                    [("p2", 6)],
                )

    def test_historical_inclusion_begins_at_cycle_closing_cutoff(self):
        archive_event = self.archive(at(2, 14))

        before = self.report(
            as_of=at(4, 11, 59),
            system_events=[archive_event],
        )

        after = self.report(
            as_of=at(4, 12, 0),
            system_events=[archive_event],
        )

        self.assertEqual(
            before.leaderboard,
            [("p2", 6)],
        )

        self.assertEqual(
            after.leaderboard,
            [("p2", 6), ("p1", 5)],
        )

    def test_archive_period_preserves_valid_points_and_exemptions(self):
        archive_event = self.archive(at(2, 14))

        result = self.report(
            system_events=[archive_event],
        )

        self.assertEqual(
            result.leaderboard,
            [("p2", 6), ("p1", 5)],
        )

    def test_archival_after_cutoff_does_not_remove_missed_penalty(self):
        self.submissions = [
            submission
            for submission in self.submissions
            if submission.submission_id != "p1-3"
        ]

        archive_event = self.archive(at(4, 12, 0))

        result = self.report(
            system_events=[archive_event],
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 7), ("p2", 6)],
        )

    def test_restoration_after_cycle_preserves_historical_totals(self):
        archive_event = self.archive(at(2, 14))

        before = self.report(
            system_events=[archive_event],
        )

        restore_event = self.restore(at(6))

        after = self.report(
            as_of=at(7),
            system_events=[
                archive_event,
                restore_event,
            ],
        )

        self.assertEqual(
            before.leaderboard,
            [("p2", 6), ("p1", 5)],
        )

        self.assertEqual(
            render_report_csv(before),
            render_report_csv(after),
        )

    def test_historical_inactive_filter_remains_independent(self):
        longer_cycle = replace(
            self.cycle,
            end_day=date(2026, 3, 6),
        )

        archive_event = self.archive(at(8))

        for include_inactive, expected in (
            (False, []),
            (True, [("p1", -12)]),
        ):
            with self.subTest(
                include_inactive=include_inactive
            ):
                result = self.report(
                    cycles=[longer_cycle],
                    memberships=[self.memberships[0]],
                    submissions=[],
                    as_of=at(9),
                    include_inactive=include_inactive,
                    system_events=[archive_event],
                )

                self.assertEqual(
                    result.leaderboard,
                    expected,
                )

    def test_departed_and_archived_member_retains_eligible_points(self):
        self.memberships[0] = replace(
            self.memberships[0],
            left_at=at(2, 12),
        )

        archive_event = self.archive(at(5))

        result = self.report(
            as_of=at(6),
            system_events=[archive_event],
        )

        self.assertEqual(
            result.leaderboard,
            [("p2", 6), ("p1", 5)],
        )

    def test_legitimate_correction_after_restoration_still_applies(self):
        archive_event = self.archive(at(5))
        restore_event = self.restore(at(6))

        correction = Correction(
            correction_id="corr1",
            cycle_id="spring26",
            participant_id="p1",
            score_day=date(2026, 3, 1),
            new_points=3,
            reason="Verified correction",
            created_at=at(7),
            admin="Test Owner",
        )

        result = self.report(
            as_of=at(8),
            corrections=[correction],
            system_events=[
                archive_event,
                restore_event,
            ],
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", 13), ("p2", 6)],
        )

    def test_planned_cycle_still_rejects_reports(self):
        with self.assertRaisesRegex(
            ValueError,
            "Cycle has not started",
        ):
            self.report(as_of=at(1, 19, 59))


class TestArchivedHistoryFilter(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.data = self.root / "data"

        self.data.mkdir()

        data_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )

        data_patch.start()
        self.addCleanup(data_patch.stop)

        self.write_rows(
            "participants.json",
            [
                {
                    "participant_id": "p1",
                    "first_name": "John",
                    "last_name": "Smith",
                    "archived": True,
                },
                {
                    "participant_id": "p2",
                    "first_name": "Jane",
                    "last_name": "Smith",
                    "archived": False,
                },
            ],
        )

        self.write_rows(
            "system_events.json",
            [
                {
                    "event_id": "archive1",
                    "event_type": "participant_archived",
                    "participant_id": "p1",
                    "created_at": at(5).isoformat(),
                    "reason": "Archived participant evidence",
                    "actor": "Test Owner",
                }
            ],
        )

        self.write_rows(
            "corrections.json",
            [
                {
                    "correction_id": "corr1",
                    "cycle_id": "spring26",
                    "participant_id": "p1",
                    "score_day": "2026-03-01",
                    "new_points": 5,
                    "reason": "Original archived member correction",
                    "created_at": at(2, 13).isoformat(),
                    "admin": "Test Owner",
                },
                {
                    "correction_id": "corr2",
                    "cycle_id": "spring26",
                    "participant_id": "p2",
                    "score_day": "2026-03-01",
                    "new_points": 3,
                    "reason": "Other participant correction",
                    "created_at": at(2, 14).isoformat(),
                    "admin": "Test Owner",
                },
            ],
        )

        self.app = create_app(
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
            }
        )

        self.client = self.app.test_client()

    def write_rows(self, filename, rows):
        save_list(
            str(self.data / filename),
            rows,
        )

    def snapshot(self):
        return {
            path.name: path.read_bytes()
            for path in self.data.iterdir()
            if path.is_file()
        }

    def test_history_dropdown_includes_archived_participant(self):
        before = self.snapshot()

        response = self.client.get("/admin/history")

        self.assertEqual(response.status_code, 200)

        self.assertIn(b'value="p1"', response.data)
        self.assertIn(b'value="p2"', response.data)
        self.assertIn(b"[Archived]", response.data)

        self.assertEqual(self.snapshot(), before)

    def test_archived_participant_history_can_be_filtered(self):
        before = self.snapshot()

        response = self.client.get(
            "/admin/history?participant_id=p1"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            b"Archived participant evidence",
            response.data,
        )

        self.assertIn(
            b"Original archived member correction",
            response.data,
        )

        self.assertNotIn(
            b"Other participant correction",
            response.data,
        )

        self.assertEqual(self.snapshot(), before)

    def test_operational_dropdown_still_excludes_archived(self):
        participant_ids = {
            row["participant_id"]
            for row in get_participant_choices()
        }

        self.assertEqual(participant_ids, {"p2"})


if __name__ == "__main__":
    unittest.main()
