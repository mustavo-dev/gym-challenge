import unittest

from types import SimpleNamespace
from tests.helpers import freeze_time
from unittest.mock import patch, mock_open
from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.main import build_parser, cmd_report
from src.gymchallenge.report_service import ReportPeriod, ReportResult

BERLIN = ZoneInfo("Europe/Berlin")

@patch("src.main.RUNTIME_TZ", ZoneInfo("Europe/Berlin"))
@patch("src.main.RUNTIME_ADMIN_NAME", "Test Admin")
class CLIReportTests(unittest.TestCase):
    def test_report_requires_cycle_id(self):
        parser = build_parser()

        with self.assertRaises(SystemExit):
            parser.parse_args([
                "report",
            ])

    def test_report_accepts_cycle_id(self):
        parser = build_parser()

        args = parser.parse_args([
            "report",
            "--cycle-id", "spring26",
        ])

        self.assertEqual(args.cycle_id, "spring26")

    def test_report_rejects_nonexistent_cycle(self):
        args = SimpleNamespace(
            cycle_id="c99",
            include_inactive=False,
        )

        with patch (
                "src.main.generate_cycle_report",
                autospec=True,
                side_effect=ValueError("Cycle not found"),
            ), patch(
                "src.main.exports_path",
                return_value="test.csv",
            ), patch(
                "builtins.open",
                new_callable=mock_open,
            ):
                with self.assertRaisesRegex(ValueError, "Cycle not found"):
                    cmd_report(args)

    def test_report_rejects_date_range_arguments(self):
        parser = build_parser()

        with self.assertRaises(SystemExit):
              parser.parse_args([
                   "report",
                   "--cycle-id", "spring26",
                   "--from", "2026-03-01",
              ])

        with self.assertRaises(SystemExit):
             parser.parse_args([
                  "report",
                  "--cycle-id", "spring26",
                  "--to", "2026-03-07",
             ])

    def test_report_delegates_to_shared_service(self):
        expected_result = ReportResult(
           cycle_id="spring26",
           period=ReportPeriod(
               start_day=date(2026, 3, 1),
               end_day=date(2026, 3, 2),
               last_completed_day=date(2026, 3, 1)),
           leaderboard=[("p1", 2)],
           display_name_map={"p1": "Walker, Luke"},
        )

        as_of = datetime(2026, 3, 2, 22, 00, tzinfo=BERLIN)
        args = SimpleNamespace(
             cycle_id="spring26",
             include_inactive=True,
        )

        with freeze_time(as_of, "src.main.datetime"), patch(
             "src.main.RUNTIME_TZ",
             new=BERLIN,
        ), patch(
             "src.main.generate_cycle_report",
             autospec=True,
             return_value=expected_result,
        ) as mock_generate, patch(
             "src.main.exports_path",
             return_value="test.csv",
        ) as mock_exports_path, patch(
             "builtins.open",
             new_callable=mock_open,
        ) as mock_file:
             result = cmd_report(args=args)

        mock_generate.assert_called_once_with(
             cycle_id="spring26",
             as_of=as_of,
             tz=BERLIN,
             include_inactive=True,
        )
        self.assertEqual(result, 0)
        mock_exports_path.assert_called_once_with("leaderboard_spring26.csv")
        mock_file.assert_called_once_with(
             "test.csv",
             "w",
             newline="",
             encoding="utf-8",
        )
        mock_file.return_value.write.assert_called_once_with(
             "Rank,Participant ID,Display Name,Total Points\r\n"
             '1,p1,"Walker, Luke",2\r\n'
        )
