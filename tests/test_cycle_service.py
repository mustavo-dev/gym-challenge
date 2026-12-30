"""Regression tests for shared cycle creation."""

import tempfile
import unittest

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.cycle_service import (
    CycleCreationError,
    get_cycle_creation_limits,
    record_cycle,
)
from src.gymchallenge.storage_json import load_list, save_list
from src.main import cmd_cycle_create
from src.ui.app import create_app
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
NOW = datetime(2026, 12, 29, 10, tzinfo=BERLIN)


class TestCycleService(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)

        path_patch = patch(
            "src.gymchallenge.cycle_service.data_path",
            side_effect=lambda name: str(self.root / name),
        )

        path_patch.start()
        self.addCleanup(path_patch.stop)

        save_list(self.root / "cycles.json", [])

        self.app = create_app(test_config={"GYM_TIMEZONE": "UTC", "TESTING": True})
        self.app.config["TESTING"] = True
        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        self.client = self.app.test_client()

    def create(self, **overrides):
        arguments = {
            "season": "winter",
            "year": 2026,
            "start_day": "2026-12-29",
            "end_day": "2026-12-31",
            "created_at": NOW,
            "tz": BERLIN,
        }

        arguments.update(overrides)

        return record_cycle(**arguments)

    def stored_cycles(self):
        return load_list(self.root / "cycles.json")

    def assert_rejected(self, message, **overrides):
        original = self.stored_cycles()

        with self.assertRaisesRegex(
            CycleCreationError,
            message,
        ):
            self.create(**overrides)

        self.assertEqual(self.stored_cycles(), original)

    def test_creates_cycle_starting_today(self):
        row = self.create()

        self.assertEqual(row["cycle_id"], "winter26")
        self.assertEqual(row["name"], "Winter 2026")
        self.assertEqual(row["start_day"], "2026-12-29")
        self.assertEqual(row["created_at"], NOW.isoformat())
        self.assertEqual(self.stored_cycles(), [row])

    def test_creates_future_cycle(self):
        row = self.create(
            season="spring",
            year=2027,
            start_day="2027-03-01",
            end_day="2027-03-31",
        )

        self.assertEqual(row["cycle_id"], "spring27")

    def test_permits_cycle_spanning_calendar_years(self):
        row = self.create(
            end_day="2027-01-15",
        )

        self.assertEqual(row["cycle_id"], "winter26")
        self.assertEqual(row["end_day"], "2027-01-15")

    def test_rejects_start_before_today(self):
        self.assert_rejected(
            "cannot be before today",
            start_day="2026-12-28",
        )

    def test_rejects_outdated_year(self):
        self.assert_rejected(
            "Year must be between 2026 and 2099",
            year=2025,
        )

    def test_rejects_unsupported_future_year(self):
        self.assert_rejected(
            "Year must be between",
            year=2100,
        )

    def test_rejects_year_start_date_mismatch(self):
        self.assert_rejected(
            "must match the start",
            year=2027,
        )

    def test_rejects_invalid_season(self):
        self.assert_rejected(
            "season must be one of",
            season="monsoon",
        )

    def test_rejects_invalid_dates(self):
        for overrides in (
            {"start_day": "2026-02-30"},
            {"end_day": "not-a-date"},
            {"start_day": "20261229"},
        ):
            with self.subTest(overrides=overrides):
                self.assert_rejected(
                    "valid YYYY-MM-DD date",
                    **overrides,
                )

    def test_rejects_end_before_start(self):
        self.assert_rejected(
            "End day must be on or after start day",
            start_day="2026-12-31",
            end_day="2026-12-30",
        )

    def test_rejects_duplicate_cycle_id(self):
        self.create()

        self.assert_rejected(
            "Cycle already exists",
            start_day="2026-12-30",
        )

    def test_rejects_overlapping_cycle(self):
        self.create()

        self.assert_rejected(
            "overlaps an existing cycle",
            season="fall",
        )

    def test_rollover_uses_configured_gym_timezone(self):
        rollover = datetime(
            2026, 12, 31, 23, 30,
            tzinfo=timezone.utc,
        )

        limits = get_cycle_creation_limits(
            now=rollover,
            tz=BERLIN,
        )

        self.assertEqual(limits["minimum_year"], 2027)

        self.assertEqual(
            limits["earliest_start_day"].isoformat(),
            "2027-01-01",
        )

        self.assert_rejected(
            "Year must be between 2027 and 2099",
            created_at=rollover,
        )

        row = self.create(
            created_at=rollover,
            year=2027,
            start_day="2027-01-01",
            end_day="2027-01-15",
        )

        self.assertEqual(row["cycle_id"], "winter27")

    def test_rejects_naive_creation_timestamp(self):
        self.assert_rejected(
            "timezone-aware",
            created_at=datetime(2026, 12, 29, 10),
        )

    def test_rejects_invalid_year(self):
        self.assert_rejected(
            "Year must be a valid integer",
            year="invalid",
        )

    def test_cli_and_ui_share_cycle_creation_service(self):
        with freeze_time(
            NOW,
            "src.main.datetime",
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ):
            result = cmd_cycle_create(
                SimpleNamespace(
                    season="winter",
                    year="2026",
                    start_day="2026-12-29",
                    end_day="2027-01-15",
                )
            )

            response = self.client.post(
                "/admin/cycles",
                data={
                    "season": "spring",
                    "year": "2027",
                    "start_day": "2027-03-01",
                    "end_day": "2027-03-31",
                },
            )

        self.assertEqual(result, 0)
        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            [row["cycle_id"] for row in self.stored_cycles()],
            ["winter26", "spring27"],
        )

    def test_ui_rejects_invalid_cycle_without_persistence(self):
        with freeze_time(
            NOW,
            "src.ui.routes.admin_routes.datetime",
        ):
            response = self.client.post(
                "/admin/cycles",
                data={
                    "season": "winter",
                    "year": "2026",
                    "start_day": "2026-12-28",
                    "end_day": "2026-12-31",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.stored_cycles(), [])

        with self.client.session_transaction() as session:
            self.assertIn(
                (
                    "error",
                    "Cycle start day cannot be before today's "
                    "date in the configured gym timezone.",
                ),
                session["_flashes"],
            )

    def test_ui_creation_limits_update_at_year_rollover(self):
        timestamps = (
            (
                datetime(
                    2026, 12, 31, 22, 59,
                    tzinfo=timezone.utc,
                ),
                "2026",
                "2026-12-31",
            ),
            (
                datetime(
                    2026, 12, 31, 23, 0,
                    tzinfo=timezone.utc,
                ),
                "2027",
                "2027-01-01",
            ),
        )

        for now, expected_year, expected_date in timestamps:
            with self.subTest(now=now):
                with freeze_time(
                    now,
                    "src.ui.routes.admin_routes.datetime",
                ), patch(
                    "src.ui.routes.admin_routes.get_cycles_for_list",
                    return_value=[],
                ):
                    response = self.client.get("/admin/cycles")

                self.assertEqual(response.status_code, 200)

                html = response.data.decode("utf-8")

                self.assertIn(
                    f'min="{expected_year}"',
                    html,
                )

                self.assertIn(
                    f'value="{expected_year}"',
                    html,
                )

                self.assertEqual(
                    html.count(f'min="{expected_date}"'),
                    2,
                )

                self.assertIn('max="2099"', html)


if __name__ == "__main__":
    unittest.main()
