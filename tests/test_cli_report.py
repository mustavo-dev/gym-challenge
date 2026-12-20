import unittest

from types import SimpleNamespace
from unittest.mock import patch, mock_open
from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.main import build_parser, cmd_report
from src.gymchallenge.models import Cycle

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
     cycle_id="spring26",
     name="spring26",
     start_day=date(2026, 3, 1),
     end_day=date(2026, 3, 31),
     created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
     active=True,
)

class CLIReportTests(unittest.TestCase):
    def test_report_requires_cycle_id(self):
        parser = build_parser()

        with self.assertRaises(SystemExit):
            parser.parse_args([
                "report",
                "--from", "2026-03-01",
                "--to", "2026-03-07",
            ])

    def test_report_accepts_cycle_id(self):
        parser = build_parser()

        args = parser.parse_args([
            "report",
            "--from", "2026-03-01",
            "--to", "2026-03-07",
            "--cycle-id", "spring26",
        ])

        self.assertEqual(args.cycle_id, "spring26")

    def test_report_rejects_nonexistent_cycle(self):
        args = SimpleNamespace(
            cycle_id="c99",
            from_day="2026-03-01",
            to_day="2026-03-07",
            include_inactive=False,
        )

        with patch (
                "src.main.load_list",
                return_value=[],
            ), patch(
                "src.main.data_path",
                return_value="test.json",
            ), patch(
                "src.main.exports_path",
                return_value="test.csv",
            ), patch(
                "builtins.open",
                new_callable=mock_open,
            ):
                with self.assertRaisesRegex(ValueError, "Cycle not found"):
                    cmd_report(args)

    def test_report_rejects_range_before_cycle_start(self):
        args = SimpleNamespace(
            cycle_id="spring26",
            from_day="2026-02-28",
            to_day="2026-03-07",
            include_inactive=False,
        )

        with patch (
                "src.main.load_list",
                return_value=[],
            ), patch(
                "src.main.data_path",
                return_value="test.json",
            ), patch(
                "src.main.exports_path",
                return_value="test.csv",
            ), patch(
                "builtins.open",
                new_callable=mock_open,
            ), patch(
                 "src.main.load_cycles",
                 return_value=[TEST_CYCLE]
            ):
                with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                    cmd_report(args)

    def test_report_rejects_range_before_after_cycle_end(self):
        args = SimpleNamespace(
            cycle_id="spring26",
            from_day="2026-03-25",
            to_day="2026-04-01",
            include_inactive=False,
        )

        with patch (
                "src.main.load_list",
                return_value=[],
            ), patch(
                "src.main.data_path",
                return_value="test.json",
            ), patch(
                "src.main.exports_path",
                return_value="test.csv",
            ), patch(
                "builtins.open",
                new_callable=mock_open,
            ), patch(
                 "src.main.load_cycles",
                 return_value=[TEST_CYCLE]
            ):
                with self.assertRaisesRegex(ValueError, "Date range outside cycle"):
                    cmd_report(args)

    def test_report_rejects_reversed_date_range(self):
        args = SimpleNamespace(
            cycle_id="spring26",
            from_day="2026-03-07",
            to_day="2026-03-01",
            include_inactive=False,
        )

        with patch (
                "src.main.load_list",
                return_value=[],
            ), patch(
                "src.main.data_path",
                return_value="test.json",
            ), patch(
                "src.main.exports_path",
                return_value="test.csv",
            ), patch(
                "builtins.open",
                new_callable=mock_open,
            ), patch(
                 "src.main.load_cycles",
                 return_value=[TEST_CYCLE]
            ):
                with self.assertRaisesRegex(ValueError, "Invalid date range"):
                    cmd_report(args)
