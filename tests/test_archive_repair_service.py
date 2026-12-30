import json
import tempfile
import unittest

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from src.gymchallenge.archive_repair_service import (
    ArchiveRepairError,
    repair_archive_state,
)
from src.gymchallenge.archive_timeline import (
    validate_archive_consistency,
)
from src.gymchallenge.dataset_reset_service import (
    RESET_DATA_FILES,
)
from src.gymchallenge.loaders import load_system_events


NOW = datetime(
    2027, 1, 10, 12, 0,
    tzinfo=timezone.utc,
)


class TestArchiveRepairService(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.runtime = self.root / "data"
        self.runtime.mkdir()

        self.backup = self.root / "backup"

        self.participants = [
            {
                "participant_id": "p1",
                "first_name": "John",
                "last_name": "Smith",
                "archived": False,
            },
            {
                "participant_id": "p2",
                "first_name": "Jane",
                "last_name": "Smith",
                "archived": False,
            },
        ]

        self.archive_event = self.make_event(
            "e1",
            "participant_archived",
            "2027-01-05T12:00:00+00:00",
        )

        self.restore_event = self.make_event(
            "e2",
            "participant_restored",
            "2027-01-06T12:00:00+00:00",
        )

        for filename in RESET_DATA_FILES:
            self.write_rows(filename, [])

        self.write_rows(
            "participants.json",
            self.participants,
        )

        self.write_rows(
            "system_events.json",
            [self.archive_event],
        )

        self.write_rows(
            "submissions.json",
            [{"submission_id": "original-submission"}],
        )

        data_patch = patch(
            "src.gymchallenge.archive_repair_service.data_dir",
            return_value=str(self.runtime),
        )

        data_patch.start()
        self.addCleanup(data_patch.stop)

    def make_event(
        self,
        event_id,
        event_type,
        created_at,
        participant_id="p1",
    ):
        return {
            "event_id": event_id,
            "event_type": event_type,
            "participant_id": participant_id,
            "created_at": created_at,
            "actor": "Test Owner",
            "reason": "Original historical event",
        }

    def write_rows(self, filename, rows):
        (self.runtime / filename).write_text(
            json.dumps(rows, indent=2) + "\n",
            encoding="utf-8",
        )

    def read_rows(self, filename):
        return json.loads(
            (self.runtime / filename).read_text(
                encoding="utf-8"
            )
        )

    def snapshot(self):
        return {
            path.name: path.read_bytes()
            for path in self.runtime.iterdir()
            if path.is_file()
        }

    def repair(self, **overrides):
        arguments = {
            "participant_id": "p1",
            "event_id": "e1",
            "confirmation": "REPAIR",
            "backup_dir": self.backup,
            "created_at": NOW,
            "actor": "Test Owner",
        }

        arguments.update(overrides)

        return repair_archive_state(**arguments)

    def assert_consistent(self):
        validate_archive_consistency(
            participant_rows=self.read_rows(
                "participants.json"
            ),
            events=load_system_events(
                self.read_rows("system_events.json")
            ),
            participant_ids=["p1", "p2"],
        )

    def test_repairs_interrupted_archive(self):
        before = self.snapshot()

        result = self.repair()

        self.assertTrue(result.changed)
        self.assertFalse(result.previous_archived)
        self.assertTrue(result.resulting_archived)

        participants = self.read_rows("participants.json")

        self.assertTrue(participants[0]["archived"])
        self.assertEqual(
            participants[1],
            self.participants[1],
        )

        after = self.snapshot()

        for filename, original in before.items():
            if filename != "participants.json":
                self.assertEqual(after[filename], original)

        self.assert_consistent()

    def test_repairs_interrupted_restoration(self):
        self.participants[0]["archived"] = True

        self.write_rows(
            "participants.json",
            self.participants,
        )

        self.write_rows(
            "system_events.json",
            [self.archive_event, self.restore_event],
        )

        before = self.snapshot()

        result = self.repair(event_id="e2")

        self.assertTrue(result.changed)
        self.assertTrue(result.previous_archived)
        self.assertFalse(result.resulting_archived)

        self.assertEqual(
            self.snapshot()["system_events.json"],
            before["system_events.json"],
        )

        self.assert_consistent()

    def test_preserves_complete_pre_repair_backup(self):
        before = self.snapshot()

        result = self.repair()

        self.assertEqual(result.backup_dir, self.backup)

        for filename, original in before.items():
            self.assertEqual(
                (self.backup / filename).read_bytes(),
                original,
            )

        manifest = json.loads(
            (self.backup / "backup-manifest.json")
            .read_text(encoding="utf-8")
        )

        self.assertEqual(
            manifest["operation"],
            "archive_state_repair",
        )

        self.assertEqual(
            manifest["participant_id"],
            "p1",
        )

        self.assertEqual(
            manifest["verified_event_id"],
            "e1",
        )

        self.assertFalse(manifest["previous_archived"])
        self.assertTrue(manifest["intended_archived"])

    def test_preserves_interrupted_write_evidence(self):
        temporary_path = (
            self.runtime / "participants.json.tmp"
        )

        evidence = b'{"interrupted write":'

        temporary_path.write_bytes(evidence)

        self.repair()

        self.assertEqual(
            (
                self.backup / "participants.json.tmp"
            ).read_bytes(),
            evidence,
        )

        self.assertFalse(temporary_path.exists())
        self.assert_consistent()

    def test_repeated_repair_is_idempotent(self):
        self.repair()

        before = self.snapshot()

        backup_before = {
            path.name: path.read_bytes()
            for path in self.backup.iterdir()
        }

        result = self.repair()

        self.assertFalse(result.changed)
        self.assertIsNone(result.backup_dir)
        self.assertEqual(self.snapshot(), before)

        self.assertEqual(
            {
                path.name: path.read_bytes()
                for path in self.backup.iterdir()
            },
            backup_before,
        )

    def test_requires_exact_confirmation(self):
        before = self.snapshot()

        for confirmation in ("repair", "REPAIR ", "", "RESET"):
            with self.subTest(confirmation=confirmation):
                with self.assertRaises(ArchiveRepairError):
                    self.repair(confirmation=confirmation)

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_missing_participant(self):
        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair(participant_id="unknown")

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_duplicate_participant(self):
        self.write_rows(
            "participants.json",
            self.participants + [self.participants[0]],
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_missing_archival_history(self):
        self.write_rows("system_events.json", [])

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_event_for_another_participant(self):
        other_event = self.make_event(
            "other",
            "participant_archived",
            "2027-01-06T12:00:00+00:00",
            participant_id="p2",
        )

        self.write_rows(
            "system_events.json",
            [self.archive_event, other_event],
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair(event_id="other")

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_outdated_event(self):
        self.write_rows(
            "system_events.json",
            [self.archive_event, self.restore_event],
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair(event_id="e1")

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_uses_chronological_event_order(self):
        self.participants[0]["archived"] = True

        self.write_rows(
            "participants.json",
            self.participants,
        )

        self.write_rows(
            "system_events.json",
            [self.restore_event, self.archive_event],
        )

        result = self.repair(event_id="e2")

        self.assertTrue(result.changed)
        self.assertFalse(result.resulting_archived)

        self.assert_consistent()

    def test_rejects_duplicate_event_identifiers(self):
        self.write_rows(
            "system_events.json",
            [self.archive_event, self.archive_event],
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_conflicting_equivalent_timestamps(self):
        conflicting_event = self.make_event(
            "e2",
            "participant_restored",
            "2027-01-05T13:00:00+01:00",
        )

        self.write_rows(
            "system_events.json",
            [self.archive_event, conflicting_event],
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_invalid_archival_timestamps(self):
        for timestamp in (
            "invalid",
            "2027-01-05T12:00:00",
            "2027-01-11T12:00:00+00:00",
        ):
            with self.subTest(timestamp=timestamp):
                event = dict(
                    self.archive_event,
                    created_at=timestamp,
                )

                self.write_rows(
                    "system_events.json",
                    [event],
                )

                before = self.snapshot()

                with self.assertRaises(ArchiveRepairError):
                    self.repair()

                self.assertEqual(self.snapshot(), before)
                self.assertFalse(self.backup.exists())

    def test_rejects_invalid_archival_flag(self):
        self.participants[0]["archived"] = "false"

        self.write_rows(
            "participants.json",
            self.participants,
        )

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.backup.exists())

    def test_rejects_existing_backup_directory(self):
        self.backup.mkdir()

        sentinel = self.backup / "existing.txt"
        sentinel.write_text("original", encoding="utf-8")

        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(self.snapshot(), before)
        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            "original",
        )

    def test_rejects_backup_inside_runtime(self):
        before = self.snapshot()

        with self.assertRaises(ArchiveRepairError):
            self.repair(
                backup_dir=self.runtime / "backup",
            )

        self.assertEqual(self.snapshot(), before)

    def test_rejects_symbolic_link_runtime_file(self):
        path = self.runtime / "participants.json"

        original_path = self.root / "external.json"

        path.rename(original_path)
        path.symlink_to(original_path)

        original = original_path.read_bytes()

        with self.assertRaises(ArchiveRepairError):
            self.repair()

        self.assertEqual(
            original_path.read_bytes(),
            original,
        )

        self.assertFalse(self.backup.exists())

    def test_backup_failure_prevents_repair(self):
        before = self.snapshot()

        with patch.object(
            Path,
            "write_bytes",
            side_effect=OSError("Injected backup failure"),
        ):
            with self.assertRaises(ArchiveRepairError):
                self.repair()

        self.assertEqual(self.snapshot(), before)

    def test_write_failure_preserves_backup_and_records(self):
        before = self.snapshot()

        with patch(
            "src.gymchallenge.storage_json.os.replace",
            side_effect=OSError("Injected repair write failure"),
        ):
            with self.assertRaises(ArchiveRepairError):
                self.repair()

        for filename, original in before.items():
            self.assertEqual(
                (self.runtime / filename).read_bytes(),
                original,
            )

            self.assertEqual(
                (self.backup / filename).read_bytes(),
                original,
            )

        self.assertTrue(
            (
                self.backup / "backup-manifest.json"
            ).exists()
        )

    def test_rejects_runtime_changes_during_preparation(self):
        from src.gymchallenge.archive_repair_service import (
            _snapshot_runtime,
        )

        original_snapshot = _snapshot_runtime(self.runtime)

        changed_snapshot = dict(original_snapshot)
        changed_snapshot["submissions.json"] = b"[]"

        with patch(
            "src.gymchallenge.archive_repair_service."
            "_snapshot_runtime",
            side_effect=[
                original_snapshot,
                changed_snapshot,
            ],
        ), patch(
            "src.gymchallenge.archive_repair_service.save_list",
        ) as mock_save:

            with self.assertRaises(ArchiveRepairError):
                self.repair()

        mock_save.assert_not_called()

        self.assertEqual(
            self.snapshot(),
            {
                filename: original
                for filename, original
                in original_snapshot.items()
                if original is not None
            },
        )

        self.assertTrue(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
