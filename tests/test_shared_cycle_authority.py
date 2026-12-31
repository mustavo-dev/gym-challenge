"""Regression coverage for AUD-012 shared cycle authority."""

import tempfile
import unittest

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.gymchallenge.cycle_timeline import CycleIntegrityError
from src.gymchallenge.lifecycle_service import (
    reconcile_cycle_lifecycle,
    record_manual_lifecycle_event,
)
from src.gymchallenge.report_service import (
    build_cycle_report,
    generate_cycle_report,
)
from src.gymchallenge.storage_json import load_list, save_list
from src.main import cmd_submission_add
from src.ui.app import create_app

from tests.helpers import freeze_time
from tests.test_cycle_authority import (
    BERLIN,
    HISTORICAL,
    CURRENT,
    PLANNED,
    OVERLAPPING,
    at,
    cycle_row,
)


class TestSharedCycleAuthority(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.data_dir = self.root / "data"
        self.data_dir.mkdir()

        self.as_of = at(10)

        self.cycles = [
            HISTORICAL,
            CURRENT,
            PLANNED,
            OVERLAPPING,
        ]

        self.paths = [
            "cycles.json",
            "participants.json",
            "memberships.json",
            "submissions.json",
            "corrections.json",
            "membership_events.json",
            "system_events.json",
        ]

        root_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )
        root_patch.start()
        self.addCleanup(root_patch.stop)

        for filename in self.paths:
            save_list(self.path(filename), [])

        save_list(
            self.path("cycles.json"),
            [cycle_row(cycle) for cycle in self.cycles],
        )

        save_list(
            self.path("participants.json"),
            [{
                "participant_id": "p1",
                "first_name": "Test",
                "last_name": "Participant",
                "created_at": at(1, 10).isoformat(),
                "archived": False,
            }],
        )

        save_list(
            self.path("memberships.json"),
            [
                {
                    "cycle_id": cycle.cycle_id,
                    "participant_id": "p1",
                    "active_in_cycle": True,
                    "joined_at": datetime.combine(
                        cycle.start_day,
                        at(1, 19).time(),
                        tzinfo=BERLIN,
                    ).isoformat(),
                    "left_at": None,
                    "inactive_reason": None,
                    "inactive_effective_score_day": None,
                }
                for cycle in (HISTORICAL, CURRENT, PLANNED)
            ],
        )

    def path(self, filename):
        return str(self.data_dir / filename)

    def snapshot(self):
        return {
            filename: (self.data_dir / filename).read_bytes()
            for filename in self.paths
        }

    def remove_overlapping_cycle(self):
        save_list(
            self.path("cycles.json"),
            [
                cycle_row(HISTORICAL),
                cycle_row(CURRENT),
                cycle_row(PLANNED),
            ],
        )

    def test_reconciliation_rejects_ambiguous_authority(self):
        before = self.snapshot()

        for cycle in (CURRENT, HISTORICAL):
            with self.subTest(cycle=cycle.cycle_id):
                with self.assertRaises(CycleIntegrityError):
                    reconcile_cycle_lifecycle(
                        cycle=cycle,
                        as_of=self.as_of,
                        tz=BERLIN,
                    )

                self.assertEqual(self.snapshot(), before)

    def test_manual_events_reject_ambiguous_authority(self):
        before = self.snapshot()

        for cycle in (CURRENT, HISTORICAL, PLANNED):
            for event_type in (
                "manual_inactive",
                "manual_reactivate",
            ):
                with self.subTest(
                    cycle=cycle.cycle_id,
                    event_type=event_type,
                ):
                    with self.assertRaises(CycleIntegrityError):
                        record_manual_lifecycle_event(
                            cycle_id=cycle.cycle_id,
                            participant_id="p1",
                            event_type=event_type,
                            effective_score_day=cycle.start_day,
                            reason="AUD-012 regression test",
                            as_of=self.as_of,
                            tz=BERLIN,
                            actor="Test Admin",
                        )

                    self.assertEqual(self.snapshot(), before)

    def test_report_generation_rejects_ambiguous_authority(self):
        before = self.snapshot()

        for cycle in (CURRENT, HISTORICAL, PLANNED):
            with self.subTest(cycle=cycle.cycle_id):
                with self.assertRaises(CycleIntegrityError):
                    generate_cycle_report(
                        cycle_id=cycle.cycle_id,
                        as_of=self.as_of,
                        tz=BERLIN,
                        include_inactive=True,
                    )

                self.assertEqual(self.snapshot(), before)

    def test_report_builder_rejects_ambiguous_authority(self):
        before = self.snapshot()

        with self.assertRaises(CycleIntegrityError):
            build_cycle_report(
                cycle_id=HISTORICAL.cycle_id,
                cycles=self.cycles,
                memberships=[],
                membership_events=[],
                submissions=[],
                corrections=[],
                participant_rows=[],
                as_of=self.as_of,
                tz=BERLIN,
                include_inactive=True,
                system_events=[],
            )

        self.assertEqual(self.snapshot(), before)

    def test_backdated_cli_submission_rejects_current_ambiguity(self):
        before = self.snapshot()

        args = SimpleNamespace(
            cycle_id=HISTORICAL.cycle_id,
            participant_id="p1",
            points="3",
            submitted_at=at(2).isoformat(),
        )

        with freeze_time(
            self.as_of,
            "src.main.datetime",
        ), patch(
            "src.main._cli_timezone",
            return_value=BERLIN,
        ):
            with self.assertRaises(CycleIntegrityError):
                cmd_submission_add(args)

        self.assertEqual(self.snapshot(), before)

    def test_ui_report_rejects_ambiguous_authority(self):
        before = self.snapshot()

        app = create_app(
            instance_path=str(self.root / "instance"),
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
            },
        )

        with freeze_time(
            self.as_of,
            "src.ui.routes.admin_routes.datetime",
        ):
            with app.test_client() as client:
                response = client.post(
                    "/admin/reports",
                    data={
                        "cycle_id": HISTORICAL.cycle_id,
                        "report_type": "leaderboard",
                        "include_inactive": "1",
                    },
                )

                self.assertEqual(response.status_code, 302)

                with client.session_transaction() as session:
                    messages = [
                        message
                        for _, message
                        in session.get("_flashes", [])
                    ]

                self.assertTrue(
                    any(
                        "Multiple active cycles detected" in message
                        for message in messages
                    )
                )

        self.assertEqual(self.snapshot(), before)

    def test_zero_active_cycles_remains_valid(self):
        save_list(
            self.path("cycles.json"),
            [
                cycle_row(HISTORICAL),
                cycle_row(PLANNED),
            ],
        )

        result = generate_cycle_report(
            cycle_id=HISTORICAL.cycle_id,
            as_of=self.as_of,
            tz=BERLIN,
            include_inactive=True,
        )

        self.assertEqual(
            result.cycle_id,
            HISTORICAL.cycle_id,
        )

    def test_normal_operations_resume_after_conflict_resolution(self):
        self.remove_overlapping_cycle()

        written = reconcile_cycle_lifecycle(
            cycle=CURRENT,
            as_of=self.as_of,
            tz=BERLIN,
        )

        self.assertEqual(len(written), 1)
        self.assertEqual(
            written[0]["event_type"],
            "auto_inactive",
        )
        self.assertEqual(
            written[0]["effective_score_day"],
            "2026-03-10",
        )

        repeated = reconcile_cycle_lifecycle(
            cycle=CURRENT,
            as_of=self.as_of,
            tz=BERLIN,
        )

        self.assertEqual(repeated, [])

        events = load_list(
            self.path("membership_events.json")
        )

        self.assertEqual(events, written)

        for cycle in (CURRENT, HISTORICAL):
            with self.subTest(cycle=cycle.cycle_id):
                result = generate_cycle_report(
                    cycle_id=cycle.cycle_id,
                    as_of=self.as_of,
                    tz=BERLIN,
                    include_inactive=True,
                )

                self.assertEqual(
                    result.cycle_id,
                    cycle.cycle_id,
                )


if __name__ == "__main__":
    unittest.main()
