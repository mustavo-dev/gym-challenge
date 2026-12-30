import io
import tempfile
import unittest

from contextlib import redirect_stdout, redirect_stderr
from datetime import date
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.main import build_parser, cmd_system_generate_demo_data
from src.gymchallenge.storage_json import load_list


BERLIN = ZoneInfo("Europe/Berlin")


@patch("src.main.RUNTIME_TZ", ZoneInfo("Europe/Berlin"))
@patch("src.main.RUNTIME_ADMIN_NAME", "Test Admin")
class TestCLIDemoData(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.destination = self.root / "demo"
        self.runtime_data = self.root / "data"
        self.runtime_data.mkdir()

        self.arguments = [
            "system",
            "generate-demo-data",
            "--cycle-id", "demo26",
            "--from-day", "2026-03-01",
            "--to-day", "2026-03-03",
            "--participants", "3",
            "--seed", "42",
            "--miss-rate", "0.0",
        ]

    def parse_args(self):
        return build_parser().parse_args(
            self.arguments + [
                "--output-dir", str(self.destination),
            ]
        )

    def test_requires_output_directory(self):
        with redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as context:
                build_parser().parse_args(self.arguments)

        self.assertEqual(context.exception.code, 2)

    def test_delegates_to_shared_services(self):
        dataset = {"participants.json": []}

        with patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.generate_demo_dataset",
            return_value=dataset,
        ) as mock_generate, patch(
            "src.main.persist_demo_dataset",
            return_value=self.destination,
        ) as mock_persist, redirect_stdout(io.StringIO()):
            result = cmd_system_generate_demo_data(
                self.parse_args()
            )

        self.assertEqual(result, 0)

        mock_generate.assert_called_once_with(
            cycle_id="demo26",
            participant_count=3,
            from_day=date(2026, 3, 1),
            to_day=date(2026, 3, 3),
            seed=42,
            miss_rate=0.0,
            tz=BERLIN,
        )

        mock_persist.assert_called_once_with(
            dataset=dataset,
            output_dir=str(self.destination),
        )

    def test_generates_isolated_dataset(self):
        sentinel = self.runtime_data / "participants.json"
        original = '[{"participant_id": "customer-p1"}]\n'

        sentinel.write_text(original, encoding="utf-8")

        with patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.gymchallenge.demo_data_service.data_dir",
            return_value=str(self.runtime_data),
        ), redirect_stdout(io.StringIO()) as output:
            result = cmd_system_generate_demo_data(
                self.parse_args()
            )

        self.assertEqual(result, 0)
        self.assertEqual(len(list(self.destination.iterdir())), 7)

        self.assertEqual(
            len(load_list(str(self.destination / "participants.json"))),
            3,
        )

        self.assertEqual(
            len(load_list(str(self.destination / "submissions.json"))),
            9,
        )

        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            original,
        )

        self.assertIn(
            str(self.destination),
            output.getvalue(),
        )

    def test_generation_failure_does_not_persist(self):
        with patch(
            "src.main.generate_demo_dataset",
            side_effect=ValueError("Invalid generation parameters"),
        ), patch(
            "src.main.persist_demo_dataset",
        ) as mock_persist:
            with self.assertRaisesRegex(
                ValueError,
                "Invalid generation parameters",
            ):
                cmd_system_generate_demo_data(self.parse_args())

        mock_persist.assert_not_called()
        self.assertFalse(self.destination.exists())

    def test_rejects_existing_output_directory(self):
        self.destination.mkdir()

        sentinel = self.destination / "existing.json"
        sentinel.write_text("[]", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "already exists"):
            cmd_system_generate_demo_data(self.parse_args())

        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            "[]",
        )
