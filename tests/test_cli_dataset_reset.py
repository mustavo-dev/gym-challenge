import io
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.main import build_parser, cmd_system_reset_dataset
from src.gymchallenge.dataset_reset_service import DatasetResetError
from src.gymchallenge.storage_json import load_list

from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
RESET_AT = datetime(2026, 12, 29, 10, 0, tzinfo=BERLIN)


@patch("src.main.RUNTIME_TZ", ZoneInfo("Europe/Berlin"))
@patch("src.main.RUNTIME_ADMIN_NAME", "Test Admin")
class TestCLIDatasetReset(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.backup = self.root / "backup"
        self.runtime_data = self.root / "data"
        self.runtime_data.mkdir()

    def parse_args(self, confirmation="RESET"):
        return build_parser().parse_args([
            "system",
            "reset-dataset",
            "--confirm", confirmation,
            "--backup-dir", str(self.backup),
        ])

    def test_requires_confirmation_and_backup_destination(self):
        cases = [
            ["--confirm", "RESET"],
            ["--backup-dir", str(self.backup)],
        ]

        for arguments in cases:
            with self.subTest(arguments=arguments):
                with redirect_stderr(io.StringIO()):
                    with self.assertRaises(SystemExit) as context:
                        build_parser().parse_args(
                            ["system", "reset-dataset"] + arguments
                        )

                self.assertEqual(context.exception.code, 2)

    def test_delegates_to_shared_reset_service(self):
        with freeze_time(
            RESET_AT,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            "Test Owner",
        ), patch(
            "src.main.reset_dataset",
            return_value=self.backup,
        ) as mock_reset, redirect_stdout(io.StringIO()):
            result = cmd_system_reset_dataset(self.parse_args())

        self.assertEqual(result, 0)

        mock_reset.assert_called_once_with(
            confirmation="RESET",
            backup_dir=str(self.backup),
            created_at=RESET_AT,
            actor="Test Owner",
        )

    def test_resets_isolated_dataset_and_preserves_backup(self):
        original = b'[{"participant_id": "p1"}]\n'

        (self.runtime_data / "participants.json").write_bytes(
            original
        )

        with freeze_time(
            RESET_AT,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            "Test Owner",
        ), patch(
            "src.gymchallenge.dataset_reset_service.data_dir",
            return_value=str(self.runtime_data),
        ), redirect_stdout(io.StringIO()) as output:
            result = cmd_system_reset_dataset(self.parse_args())

        self.assertEqual(result, 0)

        self.assertEqual(
            (self.backup / "participants.json").read_bytes(),
            original,
        )

        self.assertEqual(
            load_list(str(self.runtime_data / "participants.json")),
            [],
        )

        events = load_list(
            str(self.runtime_data / "system_events.json")
        )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "dataset_reset")
        self.assertEqual(events[0]["actor"], "Test Owner")
        self.assertEqual(
            events[0]["created_at"],
            RESET_AT.isoformat(),
        )

        self.assertIn(str(self.backup), output.getvalue())

    def test_invalid_confirmation_does_not_reset(self):
        with patch(
            "src.gymchallenge.dataset_reset_service.data_dir",
            return_value=str(self.runtime_data),
        ):
            with self.assertRaisesRegex(ValueError, "RESET"):
                cmd_system_reset_dataset(
                    self.parse_args(confirmation="cancel")
                )

        self.assertFalse(self.backup.exists())
        self.assertEqual(list(self.runtime_data.iterdir()), [])

    def test_reset_failure_does_not_report_success(self):
        with patch(
            "src.main.reset_dataset",
            side_effect=DatasetResetError("Reset failed"),
        ), redirect_stdout(io.StringIO()) as output:
            with self.assertRaisesRegex(DatasetResetError, "Reset failed"):
                cmd_system_reset_dataset(self.parse_args())

        self.assertNotIn("successfully", output.getvalue())
