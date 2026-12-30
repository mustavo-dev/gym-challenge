import tempfile
import unittest

from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from tests.helpers import freeze_time

from src.gymchallenge.archive_timeline import (
    ArchiveIntegrityError,
)
from src.gymchallenge.correction_ops import (
    CorrectionValidationError,
)
from src.gymchallenge.correction_service import (
    record_correction,
)
from src.gymchallenge.lifecycle_service import (
    record_manual_lifecycle_event,
)
from src.gymchallenge.loaders import (
    load_cycles,
    load_memberships,
)
from src.gymchallenge.participant_store import (
    ParticipantOperationError,
)
from src.gymchallenge.storage_json import load_list, save_list
from src.main import build_parser
from src.ui.app import create_app


BERLIN = ZoneInfo("Europe/Berlin")

NOW = datetime(
    2026, 3, 3, 13, 0,
    tzinfo=BERLIN,
)

ARCHIVE_TIME = datetime(
    2026, 3, 2, 14, 0,
    tzinfo=BERLIN,
)

RESTORE_TIME = datetime(
    2026, 3, 3, 12, 30,
    tzinfo=BERLIN,
)


class TestArchivedOperationRestrictions(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.data = self.root / "data"

        self.data.mkdir()

        data_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )

        data_patch.start()
        self.addCleanup(data_patch.stop)

        self.participant = {
            "participant_id": "p1",
            "first_name": "John",
            "last_name": "Smith",
            "created_at": "2026-03-01T12:00:00+01:00",
            "archived": True,
        }

        self.archive_event = {
            "event_id": "archive1",
            "event_type": "participant_archived",
            "participant_id": "p1",
            "created_at": ARCHIVE_TIME.isoformat(),
            "reason": "Administrative archival",
            "actor": "Test Owner",
        }

        self.restore_event = {
            "event_id": "restore1",
            "event_type": "participant_restored",
            "participant_id": "p1",
            "created_at": RESTORE_TIME.isoformat(),
            "reason": "Administrative restoration",
            "actor": "Test Owner",
        }

        self.membership = {
            "cycle_id": "spring26",
            "participant_id": "p1",
            "active_in_cycle": True,
            "joined_at": "2026-03-01T12:00:00+01:00",
            "left_at": None,
            "inactive_reason": None,
            "inactive_effective_score_day": None,
        }

        self.cycle = {
            "cycle_id": "spring26",
            "name": "Spring 2026",
            "start_day": "2026-03-01",
            "end_day": "2026-03-07",
            "created_at": "2026-03-01T12:00:00+01:00",
        }

        self.original_correction = {
            "correction_id": "original-correction",
            "cycle_id": "spring26",
            "participant_id": "p1",
            "score_day": "2026-03-01",
            "new_points": 2,
            "reason": "Correction before archival",
            "created_at": "2026-03-02T13:00:00+01:00",
            "admin": "Test Owner",
        }

        self.write_rows(
            "participants.json",
            [self.participant],
        )

        self.write_rows(
            "cycles.json",
            [self.cycle],
        )

        self.write_rows(
            "memberships.json",
            [self.membership],
        )

        self.write_rows(
            "system_events.json",
            [self.archive_event],
        )

        self.write_rows(
            "corrections.json",
            [self.original_correction],
        )

        self.write_rows("submissions.json", [])
        self.write_rows("membership_events.json", [])

        self.app = create_app(
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
                "ADMIN_NAME": "Test Owner",
            }
        )

        self.client = self.app.test_client()

    def write_rows(self, filename, rows):
        save_list(
            str(self.data / filename),
            rows,
        )

    def read_rows(self, filename):
        return load_list(
            str(self.data / filename)
        )

    def snapshot(self):
        return {
            path.name: path.read_bytes()
            for path in self.data.iterdir()
            if path.is_file()
        }

    def restore(self):
        self.write_rows(
            "participants.json",
            [
                {
                    **self.participant,
                    "archived": False,
                }
            ],
        )

        self.write_rows(
            "system_events.json",
            [
                self.archive_event,
                self.restore_event,
            ],
        )

    def correct(self):
        return record_correction(
            cycle_id="spring26",
            participant_id="p1",
            score_day=date(2026, 3, 1),
            new_points=5,
            reason="Administrative review",
            created_at=NOW,
            memberships=load_memberships(
                self.read_rows("memberships.json")
            ),
            cycles=load_cycles(
                self.read_rows("cycles.json")
            ),
            tz=BERLIN,
            admin="Test Owner",
        )

    def lifecycle(self, event_type):
        return record_manual_lifecycle_event(
            cycle_id="spring26",
            participant_id="p1",
            event_type=event_type,
            effective_score_day=date(2026, 3, 3),
            reason="Administrative decision",
            as_of=NOW,
            tz=BERLIN,
            actor="Test Owner",
        )

    def invoke_cli(self, arguments):
        args = build_parser().parse_args(arguments)

        with freeze_time(
            NOW,
            "src.main.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ), patch(
            "src.main.RUNTIME_ADMIN_NAME",
            "Test Owner",
        ):
            return args.func(args)

    def test_archived_participant_correction_rejected(self):
        before = self.snapshot()

        with self.assertRaises(
            CorrectionValidationError
        ) as context:
            self.correct()

        self.assertEqual(
            context.exception.code,
            "participant_archived",
        )

        self.assertEqual(self.snapshot(), before)

    def test_missing_participant_correction_rejected(self):
        self.write_rows("participants.json", [])

        before = self.snapshot()

        with self.assertRaises(
            CorrectionValidationError
        ) as context:
            self.correct()

        self.assertEqual(
            context.exception.code,
            "participant_not_found",
        )

        self.assertEqual(self.snapshot(), before)

    def test_inconsistent_archive_correction_rejected(self):
        self.write_rows("system_events.json", [])

        before = self.snapshot()

        with self.assertRaises(ArchiveIntegrityError):
            self.correct()

        self.assertEqual(self.snapshot(), before)

    def test_archived_correction_does_not_generate_id(self):
        with patch(
            "src.gymchallenge.correction_service.new_correction_id"
        ) as mock_id, patch(
            "src.gymchallenge.correction_service.append_row"
        ) as mock_append:

            with self.assertRaises(
                CorrectionValidationError
            ):
                self.correct()

        mock_id.assert_not_called()
        mock_append.assert_not_called()

    def test_restored_participant_can_receive_correction(self):
        self.restore()

        before = self.snapshot()

        row = self.correct()

        corrections = self.read_rows("corrections.json")

        self.assertEqual(
            corrections,
            [self.original_correction, row],
        )

        self.assertEqual(row["new_points"], 5)

        after = self.snapshot()

        for filename, original in before.items():
            if filename != "corrections.json":
                self.assertEqual(
                    after[filename],
                    original,
                )

    def test_manual_deactivation_rejects_archived_participant(self):
        before = self.snapshot()

        with self.assertRaises(
            ParticipantOperationError
        ) as context:
            self.lifecycle("manual_inactive")

        self.assertEqual(
            context.exception.code,
            "participant_archived",
        )

        self.assertEqual(self.snapshot(), before)

    def test_manual_reactivation_rejects_archived_participant(self):
        before = self.snapshot()

        with self.assertRaises(
            ParticipantOperationError
        ) as context:
            self.lifecycle("manual_reactivate")

        self.assertEqual(
            context.exception.code,
            "participant_archived",
        )

        self.assertEqual(self.snapshot(), before)

    def test_manual_lifecycle_rejects_missing_participant(self):
        self.write_rows("participants.json", [])

        before = self.snapshot()

        for event_type in (
            "manual_inactive",
            "manual_reactivate",
        ):
            with self.subTest(event_type=event_type):
                with self.assertRaises(
                    ParticipantOperationError
                ) as context:
                    self.lifecycle(event_type)

                self.assertEqual(
                    context.exception.code,
                    "participant_not_found",
                )

        self.assertEqual(self.snapshot(), before)

    def test_manual_lifecycle_rejects_inconsistent_archive(self):
        self.write_rows("system_events.json", [])

        before = self.snapshot()

        with self.assertRaises(ArchiveIntegrityError):
            self.lifecycle("manual_inactive")

        self.assertEqual(self.snapshot(), before)

    def test_archived_manual_event_does_not_reconcile(self):
        with patch(
            "src.gymchallenge.lifecycle_service."
            "append_membership_event"
        ) as mock_append, patch(
            "src.gymchallenge.lifecycle_service."
            "reconcile_cycle_lifecycle"
        ) as mock_reconcile:

            with self.assertRaises(
                ParticipantOperationError
            ):
                self.lifecycle("manual_inactive")

        mock_append.assert_not_called()
        mock_reconcile.assert_not_called()

    def test_restored_participant_can_receive_manual_event(self):
        self.restore()

        row = self.lifecycle("manual_inactive")

        self.assertEqual(
            row["participant_id"],
            "p1",
        )

        self.assertEqual(
            row["event_type"],
            "manual_inactive",
        )

        self.assertIn(
            row,
            self.read_rows("membership_events.json"),
        )

    def test_direct_http_correction_rejected(self):
        before = self.snapshot()

        with freeze_time(
            NOW,
            "src.ui.routes.admin_routes.datetime",
        ):
            response = self.client.post(
                "/admin/corrections",
                data={
                    "participant_id": "p1",
                    "score_day": "2026-03-01",
                    "new_points": "5",
                    "reason": "Direct HTTP attempt",
                },
            )

        self.assertEqual(response.status_code, 302)

        with self.client.session_transaction() as session:
            messages = session.get("_flashes", [])

            self.assertTrue(
                any(
                    "Archived participants" in message
                    for category, message in messages
                )
            )

        self.assertEqual(self.snapshot(), before)

    def test_cli_correction_rejected(self):
        before = self.snapshot()

        with self.assertRaises(
            CorrectionValidationError
        ) as context:
            self.invoke_cli([
                "correction",
                "add",
                "--cycle-id", "spring26",
                "--participant-id", "p1",
                "--score-day", "2026-03-01",
                "--points", "5",
                "--reason", "Direct CLI attempt",
            ])

        self.assertEqual(
            context.exception.code,
            "participant_archived",
        )

        self.assertEqual(self.snapshot(), before)

    def test_cli_lifecycle_changes_rejected(self):
        before = self.snapshot()

        for command in ("deactivate", "reactivate"):
            with self.subTest(command=command):
                with self.assertRaises(
                    ParticipantOperationError
                ) as context:
                    self.invoke_cli([
                        "membership",
                        command,
                        "--cycle-id", "spring26",
                        "--participant-id", "p1",
                        "--effective-day", "2026-03-03",
                        "--reason", "Direct CLI attempt",
                    ])

                self.assertEqual(
                    context.exception.code,
                    "participant_archived",
                )

        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
