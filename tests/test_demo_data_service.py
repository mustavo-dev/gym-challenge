import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from src.gymchallenge.demo_data_service import (
    DEMO_DATA_FILES,
    persist_demo_dataset,
)
from src.gymchallenge.storage_json import load_list, save_list


class TestDemoDataService(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.runtime_data = self.root / "data"
        self.runtime_data.mkdir()

        self.destination = self.root / "demo"

        self.dataset = {
            filename: []
            for filename in DEMO_DATA_FILES
        }

        self.dataset["participants.json"] = [
            {"participant_id": "demo-p1"}
        ]

        patcher = patch(
            "src.gymchallenge.demo_data_service.data_dir",
            return_value=str(self.runtime_data),
        )

        patcher.start()
        self.addCleanup(patcher.stop)

    def persist(self, destination=None):
        return persist_demo_dataset(
            dataset=self.dataset,
            output_dir=(
                self.destination
                if destination is None
                else destination
            ),
        )

    def test_persists_complete_isolated_dataset(self):
        result = self.persist()

        self.assertEqual(result, self.destination)

        self.assertEqual(
            {path.name for path in result.iterdir()},
            set(DEMO_DATA_FILES),
        )

        for filename, expected_rows in self.dataset.items():
            self.assertEqual(
                load_list(str(result / filename)),
                expected_rows,
            )

    def test_preserves_existing_runtime_data(self):
        sentinel = self.runtime_data / "participants.json"
        original = '[{"participant_id": "customer-p1"}]\n'

        sentinel.write_text(original, encoding="utf-8")

        self.persist()

        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            original,
        )

        self.assertEqual(
            list(self.runtime_data.iterdir()),
            [sentinel],
        )

    def test_rejects_runtime_data_directory(self):
        with self.assertRaisesRegex(ValueError, "runtime data"):
            self.persist(self.runtime_data)

    def test_rejects_runtime_data_subdirectory(self):
        destination = self.runtime_data / "demo"

        with self.assertRaisesRegex(ValueError, "runtime data"):
            self.persist(destination)

        self.assertFalse(destination.exists())

    def test_rejects_symbolic_link(self):
        destination = self.root / "linked-demo"
        destination.symlink_to(
            self.runtime_data,
            target_is_directory=True,
        )

        with self.assertRaisesRegex(ValueError, "symbolic link"):
            self.persist(destination)

    def test_rejects_existing_output_directory(self):
        self.destination.mkdir()

        sentinel = self.destination / "existing.json"
        sentinel.write_text("[]", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "already exists"):
            self.persist()

        self.assertEqual(
            sentinel.read_text(encoding="utf-8"),
            "[]",
        )

    def test_rejects_repeated_generation(self):
        self.persist()

        with self.assertRaisesRegex(ValueError, "already exists"):
            self.persist()

        self.assertEqual(
            load_list(
                str(self.destination / "participants.json")
            ),
            self.dataset["participants.json"],
        )

    def test_rejects_incomplete_dataset(self):
        del self.dataset["system_events.json"]

        with self.assertRaisesRegex(ValueError, "file collection"):
            self.persist()

        self.assertFalse(self.destination.exists())

    def test_rejects_invalid_record_collection(self):
        self.dataset["participants.json"] = ["invalid"]

        with self.assertRaisesRegex(ValueError, "Invalid demo dataset records"):
            self.persist()

        self.assertFalse(self.destination.exists())

    def test_cleans_up_after_storage_failure(self):
        def fail_after_first_write(path, rows):
            if Path(path).name == "cycles.json":
                save_list(path, rows)
                return

            self.assertTrue(
                (self.destination / "cycles.json").exists()
            )

            raise OSError("Simulated storage failure")

        with patch(
            "src.gymchallenge.demo_data_service.save_list",
            side_effect=fail_after_first_write,
        ):
            with self.assertRaisesRegex(
                OSError,
                "Simulated storage failure",
            ):
                self.persist()

        self.assertFalse(self.destination.exists())

    def test_rejects_runtime_data_through_symbolic_parent(self):
        alias = self.root / "data-alias"

        alias.symlink_to(
            self.runtime_data,
            target_is_directory=True,
        )

        with self.assertRaisesRegex(ValueError, "runtime data"):
            self.persist(alias / "demo")

        self.assertFalse((self.runtime_data / "demo").exists())

if __name__ == "__main__":
    unittest.main()
