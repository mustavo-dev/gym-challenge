"""Regression coverage for AUD-015 shared participant creation."""

import tempfile
import unittest

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.participant_service import (
    ParticipantCreationError,
    record_participant,
)
from src.gymchallenge.storage_json import load_list, save_list
from src.main import cmd_participant_add
from src.ui.app import create_app
from tests.helpers import freeze_time


TZ = ZoneInfo("Europe/Berlin")

NOW = datetime(
    2026, 3, 16, 15, 30,
    tzinfo=TZ,
)


class TestParticipantService(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.data_dir = self.root / "data"
        self.data_dir.mkdir()

        self.participants_path = (
            self.data_dir / "participants.json"
        )

        root_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )

        root_patch.start()
        self.addCleanup(root_patch.stop)

        self.write_rows([])

        self.app = create_app(
            instance_path=str(self.root / "instance"),
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
                "SECRET_KEY": "isolated-participant-service-test",
            },
        )

        self.client = self.app.test_client()

    def read_rows(self):
        return load_list(str(self.participants_path))

    def write_rows(self, rows):
        save_list(str(self.participants_path), rows)

    def create(
        self,
        first="John",
        last="Smith",
        created_at=NOW,
    ):
        return record_participant(
            first_name=first,
            last_name=last,
            created_at=created_at,
        )

    def cli_create(self, first, last):
        with freeze_time(
            NOW,
            "src.main.datetime",
        ), patch(
            "src.main._cli_timezone",
            return_value=TZ,
        ):
            return cmd_participant_add(
                SimpleNamespace(
                    first=first,
                    last=last,
                )
            )

    def ui_create(self, first, last):
        with freeze_time(
            NOW,
            "src.ui.routes.admin_routes.datetime",
        ):
            return self.client.post(
                "/admin/participants",
                data={
                    "first_name": first,
                    "last_name": last,
                },
            )

    def test_creates_complete_participant_record(self):
        row = self.create(
            first="  John  ",
            last="  Smith  ",
        )

        expected = {
            "participant_id": "smith-john-01",
            "first_name": "John",
            "last_name": "Smith",
            "created_at": NOW.isoformat(),
            "archived": False,
        }

        self.assertEqual(row, expected)
        self.assertEqual(self.read_rows(), [expected])

    def test_blank_names_rejected_before_storage_access(self):
        for first, last in (
            ("", "Smith"),
            ("John", ""),
            ("  ", "Smith"),
            ("John", "  "),
        ):
            with self.subTest(first=first, last=last):
                with patch(
                    "src.gymchallenge.participant_service.load_list",
                ) as mock_load:
                    with self.assertRaises(
                        ParticipantCreationError
                    ):
                        self.create(
                            first=first,
                            last=last,
                        )

                mock_load.assert_not_called()

        self.assertEqual(self.read_rows(), [])

    def test_naive_timestamp_rejected_before_storage_access(self):
        with patch(
            "src.gymchallenge.participant_service.load_list",
        ) as mock_load:
            with self.assertRaisesRegex(
                ParticipantCreationError,
                "timezone-aware",
            ):
                self.create(
                    created_at=NOW.replace(tzinfo=None),
                )

        mock_load.assert_not_called()
        self.assertEqual(self.read_rows(), [])

    def test_duplicate_names_ignore_case_and_whitespace(self):
        original = self.create(
            first="John A.",
            last="Smith",
        )

        before = self.participants_path.read_bytes()

        for first, last in (
            ("John A.", "Smith"),
            ("JOHN A.", "SMITH"),
            ("  John  A.  ", "  Smith  "),
        ):
            with self.subTest(first=first, last=last):
                with self.assertRaisesRegex(
                    ParticipantCreationError,
                    "already exists",
                ):
                    self.create(first=first, last=last)

                self.assertEqual(
                    self.participants_path.read_bytes(),
                    before,
                )

        self.assertEqual(self.read_rows(), [original])

    def test_archived_and_legacy_names_remain_reserved(self):
        archived = {
            **self.create(),
            "archived": True,
        }

        legacy = {
            "participant_id": "walker-luke-01",
            "first_name": "Luke",
            "last_name": "Walker",
            "created_at": NOW.isoformat(),
        }

        self.write_rows([archived, legacy])

        before = self.participants_path.read_bytes()

        for first, last in (
            ("John", "Smith"),
            ("Luke", "Walker"),
        ):
            with self.subTest(first=first, last=last):
                with self.assertRaisesRegex(
                    ParticipantCreationError,
                    "already exists",
                ):
                    self.create(first=first, last=last)

                self.assertEqual(
                    self.participants_path.read_bytes(),
                    before,
                )

    def test_distinguishable_names_are_accepted(self):
        first = self.create("John A.", "Smith")
        second = self.create("John B.", "Smith")

        self.assertNotEqual(
            first["participant_id"],
            second["participant_id"],
        )

        self.assertEqual(
            self.read_rows(),
            [first, second],
        )

        self.assertFalse(first["archived"])
        self.assertFalse(second["archived"])

    def test_collision_safe_ids_remain_supported(self):
        first = self.create("Anne Marie", "Smith")
        second = self.create("Anne-Marie", "Smith")

        self.assertEqual(
            first["participant_id"],
            "smith-anne-marie-01",
        )

        self.assertEqual(
            second["participant_id"],
            "smith-anne-marie-02",
        )

        self.assertEqual(
            self.read_rows(),
            [first, second],
        )

    def test_cli_and_ui_create_identical_records(self):
        self.assertEqual(
            self.cli_create("John", "Smith"),
            0,
        )

        cli_rows = self.read_rows()

        self.assertEqual(len(cli_rows), 1)

        # Clear only the disposable test dataset.
        self.write_rows([])

        response = self.ui_create("John", "Smith")

        self.assertEqual(response.status_code, 302)

        ui_rows = self.read_rows()

        self.assertEqual(ui_rows, cli_rows)

        self.assertEqual(
            set(ui_rows[0]),
            {
                "participant_id",
                "first_name",
                "last_name",
                "created_at",
                "archived",
            },
        )

        self.assertFalse(ui_rows[0]["archived"])

    def test_cli_and_ui_reject_duplicate_names(self):
        self.create("John", "Smith")

        before = self.participants_path.read_bytes()

        with self.assertRaisesRegex(
            ParticipantCreationError,
            "already exists",
        ):
            self.cli_create("JOHN", "Smith")

        response = self.ui_create("John", "SMITH")

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as session:
            messages = session.get("_flashes", [])

        self.assertTrue(
            any(
                category == "error"
                and "middle initial" in message
                for category, message in messages
            )
        )

        self.assertEqual(
            self.participants_path.read_bytes(),
            before,
        )

    def test_cli_and_ui_reject_blank_names(self):
        before = self.participants_path.read_bytes()

        with self.assertRaises(ParticipantCreationError):
            self.cli_create("", "Smith")

        response = self.ui_create("John", " ")

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as session:
            messages = session.get("_flashes", [])

        self.assertTrue(
            any(
                category == "error"
                and "required" in message
                for category, message in messages
            )
        )

        self.assertEqual(
            self.participants_path.read_bytes(),
            before,
        )

    def test_storage_failure_does_not_change_existing_records(self):
        self.create()

        before = self.participants_path.read_bytes()

        with patch(
            "src.gymchallenge.participant_service.save_list",
            side_effect=OSError("Injected storage failure"),
        ):
            with self.assertRaises(OSError):
                self.create("Jane", "Smith")

        self.assertEqual(
            self.participants_path.read_bytes(),
            before,
        )


if __name__ == "__main__":
    unittest.main()
