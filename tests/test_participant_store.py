import unittest

from src.gymchallenge.participant_store import (
    archive_participant_row,
    restore_participant_row,
)


class TestParticipantStore(unittest.TestCase):

    def test_archive_changes_state_once(self):
        rows = [
            {"participant_id": "p1", "archived": False}
        ]

        self.assertTrue(archive_participant_row(rows, "p1"))
        self.assertTrue(rows[0]["archived"])

        self.assertFalse(archive_participant_row(rows, "p1"))
        self.assertTrue(rows[0]["archived"])

    def test_restore_changes_state_once(self):
        rows = [
            {"participant_id": "p1", "archived": True}
        ]

        self.assertTrue(restore_participant_row(rows, "p1"))
        self.assertFalse(rows[0]["archived"])

        self.assertFalse(restore_participant_row(rows, "p1"))
        self.assertFalse(rows[0]["archived"])

    def test_missing_participant_does_not_change_records(self):
        rows = [
            {"participant_id": "p1", "archived": False}
        ]

        self.assertFalse(archive_participant_row(rows, "missing"))
        self.assertFalse(restore_participant_row(rows, "missing"))

        self.assertEqual(
            rows,
            [{"participant_id": "p1", "archived": False}],
        )

    def test_legacy_record_without_archived_field(self):
        rows = [
            {"participant_id": "p1"}
        ]

        self.assertFalse(restore_participant_row(rows, "p1"))

        self.assertTrue(archive_participant_row(rows, "p1"))
        self.assertTrue(rows[0]["archived"])
