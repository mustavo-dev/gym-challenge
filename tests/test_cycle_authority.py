"""Regression tests for authoritative active-cycle selection."""

import unittest

from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.main import cmd_submission_add

from src.gymchallenge.cycle_timeline import (
    CycleIntegrityError,
    select_active_cycle,
)
from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.submission_service import record_submission

from src.ui.app import create_app
from src.ui.routes.admin_routes import _reconcile_started_cycles

from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")


def at(day, hour=21):
    return datetime(
        2026, 3, day, hour, 0,
        tzinfo=BERLIN,
    )


def make_cycle(cycle_id, start_day, end_day):
    return Cycle(
        cycle_id=cycle_id,
        name=cycle_id,
        start_day=date(2026, 3, start_day),
        end_day=date(2026, 3, end_day),
        created_at=at(1, 10),
    )


def cycle_row(cycle):
    return {
        "cycle_id": cycle.cycle_id,
        "name": cycle.name,
        "start_day": cycle.start_day.isoformat(),
        "end_day": cycle.end_day.isoformat(),
        "created_at": cycle.created_at.isoformat(),
    }


HISTORICAL = make_cycle("historical", 1, 5)
CURRENT = make_cycle("current", 6, 15)
PLANNED = make_cycle("planned", 16, 25)
OVERLAPPING = make_cycle("overlapping", 8, 20)

MEMBERSHIP = Membership(
    cycle_id="current",
    participant_id="p1",
    active_in_cycle=True,
    joined_at=at(6, 19),
)


class TestCycleAuthority(unittest.TestCase):

    def test_selects_only_active_cycle(self):
        for cycles in (
            [HISTORICAL, CURRENT, PLANNED],
            [PLANNED, HISTORICAL, CURRENT],
        ):
            with self.subTest(cycles=cycles):
                self.assertEqual(
                    select_active_cycle(
                        cycles=cycles,
                        now=at(10),
                        tz=BERLIN,
                    ),
                    CURRENT,
                )

    def test_no_active_cycle_is_valid(self):
        self.assertIsNone(
            select_active_cycle(
                cycles=[HISTORICAL, PLANNED],
                now=at(10),
                tz=BERLIN,
            )
        )

        self.assertIsNone(
            select_active_cycle(
                cycles=[],
                now=at(10),
                tz=BERLIN,
            )
        )

    def test_exact_cycle_boundaries(self):
        for timestamp, expected in (
            (at(6, 19), None),
            (at(6, 20), CURRENT),
            (at(16, 11), CURRENT),
            (at(16, 12), None),
        ):
            with self.subTest(timestamp=timestamp):
                self.assertEqual(
                    select_active_cycle(
                        cycles=[CURRENT],
                        now=timestamp,
                        tz=BERLIN,
                    ),
                    expected,
                )

    def test_rejects_multiple_active_cycles(self):
        for cycles in (
            [CURRENT, OVERLAPPING],
            [OVERLAPPING, CURRENT],
        ):
            with self.subTest(cycles=cycles):
                with self.assertRaisesRegex(
                    CycleIntegrityError,
                    "Multiple active cycles detected",
                ):
                    select_active_cycle(
                        cycles=cycles,
                        now=at(10),
                        tz=BERLIN,
                    )

    def test_rejects_naive_timestamp(self):
        with self.assertRaisesRegex(
            ValueError,
            "timezone-aware",
        ):
            select_active_cycle(
                cycles=[],
                now=datetime(2026, 3, 10, 21),
                tz=BERLIN,
            )

    def test_ambiguous_submission_cannot_persist(self):
        with patch(
            "src.gymchallenge.submission_service.load_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.new_submission_id",
        ) as mock_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append:

            with self.assertRaises(CycleIntegrityError):
                record_submission(
                    cycle_id="current",
                    participant_id="p1",
                    points=3,
                    submitted_at=at(10),
                    memberships=[MEMBERSHIP],
                    cycles=[CURRENT, OVERLAPPING],
                    tz=BERLIN,
                    source="manual",
                )

        mock_id.assert_not_called()
        mock_append.assert_not_called()

    def test_admin_reconciliation_rejects_ambiguous_cycles(self):
        with patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[
                cycle_row(CURRENT),
                cycle_row(OVERLAPPING),
            ],
        ), patch(
            "src.ui.routes.admin_routes.reconcile_cycle_lifecycle",
        ) as mock_reconcile:

            with self.assertRaises(CycleIntegrityError):
                _reconcile_started_cycles(
                    as_of=at(10),
                    tz=BERLIN,
                )

        mock_reconcile.assert_not_called()

    def test_ui_rejects_ambiguous_get_and_post_requests(self):
        app = create_app(test_config={"GYM_TIMEZONE": "UTC", "TESTING": True})
        app.config["TESTING"] = True
        app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        rows = {
            "cycles.json": [
                cycle_row(CURRENT),
                cycle_row(OVERLAPPING),
            ],
            "memberships.json": [],
            "participants.json": [],
        }

        with freeze_time(
            at(10),
            "datetime.datetime",
        ), patch(
            "src.ui.services.submit_ui_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=lambda path: rows[path],
        ), patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_reconcile, patch(
            "src.gymchallenge.submission_service.record_submission",
        ) as mock_submit:

            with app.test_client() as client:
                responses = [
                    client.get("/submit"),
                    client.post(
                        "/submit",
                        data={
                            "participant_id": "p1",
                            "points": "3",
                        },
                    ),
                ]

        for response in responses:
            self.assertEqual(response.status_code, 503)

            self.assertIn(
                b"Submissions are temporarily unavailable.",
                response.data,
            )

            self.assertNotIn(
                b"cycles.json",
                response.data,
            )

        mock_submit.assert_not_called()
        mock_reconcile.assert_not_called()

    def test_cli_rejects_future_submission_before_storage_access(self):
        for cycle_id, submitted_at in (
            ("current", at(11)),
            ("planned", at(16)),
        ):
            with self.subTest(cycle_id=cycle_id):
                args = SimpleNamespace(
                    cycle_id=cycle_id,
                    participant_id="p1",
                    points="3",
                    submitted_at=submitted_at.isoformat(),
                )

                with freeze_time(
                    at(10),
                    "src.main.datetime",
                ), patch(
                    "src.main.RUNTIME_TZ",
                    BERLIN,
                ), patch(
                    "src.main.load_list",
                ) as mock_load, patch(
                    "src.main.record_submission",
                ) as mock_record, patch(
                    "src.main.reconcile_cycle_lifecycle",
                ) as mock_reconcile:

                    with self.assertRaisesRegex(
                        ValueError,
                        "cannot be in the future",
                    ):
                        cmd_submission_add(args)

                mock_load.assert_not_called()
                mock_record.assert_not_called()
                mock_reconcile.assert_not_called()

    def test_cli_rejects_future_submission_across_dst_fold(self):
        as_of = datetime(
            2026, 10, 25, 2, 15,
            tzinfo=BERLIN,
            fold=0,
        )

        submitted_at = datetime(
            2026, 10, 25, 2, 15,
            tzinfo=BERLIN,
            fold=1,
        )

        args = SimpleNamespace(
            cycle_id="fall26",
            participant_id="p1",
            points="3",
            submitted_at=submitted_at.isoformat(),
        )

        with freeze_time(
            as_of,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.load_list",
        ) as mock_load, patch(
            "src.main.record_submission",
        ) as mock_record, patch(
            "src.main.reconcile_cycle_lifecycle",
        ) as mock_reconcile:

            with self.assertRaisesRegex(
                ValueError,
                "cannot be in the future",
            ):
                cmd_submission_add(args)

        mock_load.assert_not_called()
        mock_record.assert_not_called()
        mock_reconcile.assert_not_called()

if __name__ == "__main__":
    unittest.main()
