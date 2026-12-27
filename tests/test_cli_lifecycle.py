"""CLI regression tests for shared lifecycle reconciliation."""

import argparse
import unittest

from contextlib import redirect_stderr
from datetime import date, datetime
from io import StringIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle
from src.main import(
    build_parser,
    cmd_system_reconcile_lifecycle,
    cmd_membership_deactivate,
    cmd_membership_reactivate,
)
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="spring26",
    name="Spring 2026",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 14),
    created_at=datetime(2026, 3, 1, 19, 0, tzinfo=BERLIN),
    active=True,
)


class CLILifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        lifecycle_patch = patch(
            "src.main.reconcile_cycle_lifecycle",
            return_value=[],
        )
        self.mock_reconcile = lifecycle_patch.start()
        self.addCleanup(lifecycle_patch.stop)

    def test_reconcile_lifecycle_accepts_cycle_id(self):
        args = build_parser().parse_args([
            "system",
            "reconcile-lifecycle",
            "--cycle-id",
            "spring26",
        ])

        self.assertEqual(args.cycle_id, "spring26")
        self.assertIs(args.func, cmd_system_reconcile_lifecycle)

    def test_reconcile_lifecycle_rejects_invalid_arguments(self):
        cases = [
            [],
            ["--cycle-id", "spring26", "--from", "2026-03-01"],
            ["--cycle-id", "spring26", "--to", "2026-03-14"],
        ]

        for arguments in cases:
            with self.subTest(arguments=arguments):
                with redirect_stderr(StringIO()):
                    with self.assertRaises(SystemExit) as exc:
                        build_parser().parse_args([
                            "system",
                            "reconcile-lifecycle",
                            *arguments,
                        ])

                self.assertEqual(exc.exception.code, 2)

    def test_legacy_lifecycle_commands_are_retired(self):
        for command in ("apply-auto-inactive", "apply-auto-reactivate"):
            with self.subTest(command=command):
                with redirect_stderr(StringIO()):
                    with self.assertRaises(SystemExit) as exc:
                        build_parser().parse_args([
                            "system",
                            command,
                        ])

                self.assertEqual(exc.exception.code, 2)

    def test_reconciles_active_and_closed_cycles(self):
        timestamps = [
            datetime(2026, 3, 5, 12, 0, tzinfo=BERLIN),
            datetime(2026, 3, 15, 12, 0, tzinfo=BERLIN),
        ]

        for as_of in timestamps:
            with self.subTest(as_of=as_of):
                self.mock_reconcile.reset_mock()

                with freeze_time(
                    as_of,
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
                ), patch("builtins.print"):
                    result = cmd_system_reconcile_lifecycle(
                        argparse.Namespace(cycle_id="spring26"),
                    )

                self.assertEqual(result, 0)
                self.mock_reconcile.assert_called_once_with(
                    cycle=TEST_CYCLE,
                    as_of=as_of,
                    tz=BERLIN,
                )

    def test_rejects_unknown_and_planned_cycles(self):
        as_of = datetime(2026, 3, 1, 19, 0, tzinfo=BERLIN)

        cases = [
            ("unknown26", "Cycle not found"),
            ("spring26", "Cycle has not started"),
        ]

        for cycle_id, expected_error in cases:
            with self.subTest(cycle_id=cycle_id):
                self.mock_reconcile.reset_mock()

                with freeze_time(
                    as_of,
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
                ):
                    with self.assertRaisesRegex(
                        ValueError,
                        expected_error,
                    ):
                        cmd_system_reconcile_lifecycle(
                            argparse.Namespace(cycle_id=cycle_id),
                        )

                self.mock_reconcile.assert_not_called()

    def test_manual_membership_commands_delegate_to_shared_service(self):
        as_of = datetime(2026, 3, 6, 12, 0, tzinfo=BERLIN)

        cases = [
            (cmd_membership_deactivate, "manual_inactive"),
            (cmd_membership_reactivate, "manual_reactivate"),
        ]

        args = argparse.Namespace(
            cycle_id="spring26",
            participant_id="p1",
            effective_day="2026-03-05",
            reason="Administrative decision",
        )

        for command, event_type in cases:
            with self.subTest(event_type=event_type):
                with freeze_time(
                    as_of,
                    "src.main.datetime",
                ), patch(
                    "src.main.RUNTIME_TZ",
                    BERLIN,
                ), patch(
                    "src.main.RUNTIME_ADMIN_NAME",
                    "test-admin",
                ), patch(
                    "src.main.record_manual_lifecycle_event",
                    return_value={
                        "cycle_id": "spring26",
                        "participant_id": "p1",
                        "effective_score_day": "2026-03-05",
                    },
                ) as mock_record, patch("builtins.print"):
                    result = command(args)

                self.assertEqual(result, 0)
                mock_record.assert_called_once_with(
                    cycle_id="spring26",
                    participant_id="p1",
                    event_type=event_type,
                    effective_score_day=date(2026, 3, 5),
                    reason="Administrative decision",
                    as_of=as_of,
                    tz=BERLIN,
                    actor="test-admin",
                )

if __name__ == "__main__":
    unittest.main()
