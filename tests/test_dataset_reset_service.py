import json
import tempfile
import unittest

from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.dataset_reset_service import (
    RESET_DATA_FILES,
    DatasetResetError,
    reset_dataset,
)
from src.gymchallenge.storage_json import load_list, save_list


BERLIN = ZoneInfo("Europe/Berlin")
RESET_AT = datetime(2026, 12, 29, 10, 0, tzinfo=BERLIN)


class TestDatasetResetService(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.runtime_data = self.root / "data"
        self.runtime_data.mkdir()

        self.backup = self.root / "backup"

        self.originals = {}

        for filename in RESET_DATA_FILES:
            contents = f'[{{"original": "{filename}"}}]\n'.encode()

            (self.runtime_data / filename).write_bytes(contents)
            self.originals[filename] = contents

        patcher = patch(
            "src.gymchallenge.dataset_reset_service.data_dir",
            return_value=str(self.runtime_data),
        )

        patcher.start()
        self.addCleanup(patcher.stop)

    def reset(self, **overrides):
        arguments = {
            "confirmation": "RESET",
            "backup_dir": self.backup,
            "created_at": RESET_AT,
            "actor": "Test Owner",
        }

        arguments.update(overrides)

        return reset_dataset(**arguments)

    def assert_original_data_preserved(self):
        for filename, contents in self.originals.items():
            self.assertEqual(
                (self.runtime_data / filename).read_bytes(),
                contents,
            )

    def assert_backup_preserved(self):
        for filename, contents in self.originals.items():
            self.assertEqual(
                (self.backup / filename).read_bytes(),
                contents,
            )

    def test_creates_complete_backup_and_resets_dataset(self):
        result = self.reset()

        self.assertEqual(result, self.backup)
        self.assert_backup_preserved()

        for filename in RESET_DATA_FILES:
            if filename == "system_events.json":
                continue

            self.assertEqual(
                load_list(str(self.runtime_data / filename)),
                [],
            )

        events = load_list(
            str(self.runtime_data / "system_events.json")
        )

        self.assertEqual(len(events), 1)

        event = events[0]

        self.assertTrue(event["event_id"])
        self.assertEqual(event["event_type"], "dataset_reset")
        self.assertIsNone(event["participant_id"])
        self.assertEqual(event["actor"], "Test Owner")
        self.assertEqual(
            event["created_at"],
            RESET_AT.isoformat(),
        )
        self.assertEqual(
            event["reason"],
            "Developer-authorized dataset reset",
        )

    def test_requires_exact_confirmation(self):
        for confirmation in ("", "reset", " RESET ", "YES"):
            with self.subTest(confirmation=confirmation):
                with self.assertRaisesRegex(ValueError, "RESET"):
                    self.reset(confirmation=confirmation)

        self.assert_original_data_preserved()
        self.assertFalse(self.backup.exists())

    def test_rejects_naive_timestamp(self):
        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.reset(created_at=RESET_AT.replace(tzinfo=None))

        self.assert_original_data_preserved()

    def test_rejects_blank_actor(self):
        with self.assertRaisesRegex(ValueError, "actor"):
            self.reset(actor=" ")

        self.assert_original_data_preserved()

    def test_rejects_existing_backup_directory(self):
        self.backup.mkdir()

        sentinel = self.backup / "existing.txt"
        sentinel.write_text("protected", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "already exists"):
            self.reset()

        self.assert_original_data_preserved()

        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            "protected",
        )

    def test_rejects_backup_inside_runtime_data(self):
        destination = self.runtime_data / "backup"

        with self.assertRaisesRegex(ValueError, "runtime data"):
            self.reset(backup_dir=destination)

        self.assert_original_data_preserved()
        self.assertFalse(destination.exists())

    def test_rejects_symbolic_link_destination(self):
        self.backup.symlink_to(
            self.runtime_data,
            target_is_directory=True,
        )

        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.reset()

        self.assert_original_data_preserved()

    def test_rejects_unresolved_temporary_runtime_file(self):
        temporary = self.runtime_data / "participants.json.tmp"
        temporary.write_bytes(b"unfinished write")

        with self.assertRaisesRegex(ValueError, "temporary runtime file"):
            self.reset()

        self.assert_original_data_preserved()
        self.assertEqual(temporary.read_bytes(), b"unfinished write")
        self.assertFalse(self.backup.exists())

    def test_backup_failure_prevents_reset(self):
        with patch(
            "src.gymchallenge.dataset_reset_service.Path.write_bytes",
            side_effect=OSError("Backup storage failure"),
        ):
            with self.assertRaisesRegex(OSError, "Backup storage failure"):
                self.reset()

        self.assert_original_data_preserved()
        self.assertFalse(self.backup.exists())

    def test_reset_failure_restores_original_records(self):
        def fail_during_reset(path, rows):
            save_list(path, rows)

            if Path(path).name == "submissions.json":
                raise OSError("Reset storage failure")

        with patch(
            "src.gymchallenge.dataset_reset_service.save_list",
            side_effect=fail_during_reset,
        ):
            with self.assertRaisesRegex(
                DatasetResetError,
                "Original records restored",
            ):
                self.reset()

        self.assert_original_data_preserved()
        self.assert_backup_preserved()

    def test_backup_manifest_records_absent_files(self):
        filename = "corrections.json"

        (self.runtime_data / filename).unlink()
        del self.originals[filename]

        self.reset()

        manifest = json.loads(
            (self.backup / "backup-manifest.json").read_text(
                encoding="utf-8"
            )
        )

        self.assertIn(filename, manifest["absent_files"])
        self.assertNotIn(filename, manifest["existing_files"])
        self.assertFalse((self.backup / filename).exists())

        self.assertEqual(
            load_list(str(self.runtime_data / filename)),
            [],
        )

    def test_recovery_restores_original_file_absence(self):
        filename = "participants.json"

        (self.runtime_data / filename).unlink()
        del self.originals[filename]

        def fail_during_reset(path, rows):
            save_list(path, rows)

            if Path(path).name == "memberships.json":
                raise OSError("Reset storage failure")

        with patch(
            "src.gymchallenge.dataset_reset_service.save_list",
            side_effect=fail_during_reset,
        ):
            with self.assertRaises(DatasetResetError):
                self.reset()

        self.assertFalse((self.runtime_data / filename).exists())
        self.assert_original_data_preserved()
        self.assert_backup_preserved()

    def test_incomplete_recovery_preserves_backup_and_reports_failure(self):
        def fail_during_reset(path, rows):
            save_list(path, rows)

            if Path(path).name == "memberships.json":
                raise OSError("Reset storage failure")

        with patch(
            "src.gymchallenge.dataset_reset_service.save_list",
            side_effect=fail_during_reset,
        ), patch(
            "src.gymchallenge.dataset_reset_service._restore_file",
            side_effect=OSError("Recovery storage failure"),
        ):
            with self.assertRaisesRegex(
                DatasetResetError,
                "recovery was incomplete",
            ) as context:
                self.reset()

        self.assert_backup_preserved()

        self.assertIn(
            str(self.backup),
            str(context.exception),
        )
