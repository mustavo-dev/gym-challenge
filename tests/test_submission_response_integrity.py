"""Integration coverage for AUD-006 submission response integrity."""

import unittest

from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.storage_json import load_list, save_list
from src.main import cmd_submission_add
from src.ui.app import create_app
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
CYCLE_ID = "winter27"
PARTICIPANT_ID = "p1"

INACTIVITY_TIME = datetime(
    2027, 1, 8, 13, 0, tzinfo=BERLIN
)

SUBMISSION_TIME = datetime(
    2027, 1, 8, 21, 0, tzinfo=BERLIN
)


class TestSubmissionResponseIntegrity(unittest.TestCase):

    def setUp(self):
        temporary_directory = TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.data_dir = self.root / "data"
        self.data_dir.mkdir()

        instance_dir = self.root / "instance"
        instance_dir.mkdir()

        path_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )
        path_patch.start()
        self.addCleanup(path_patch.stop)

        timezone_patch = patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        )
        timezone_patch.start()
        self.addCleanup(timezone_patch.stop)

        self.app = create_app(
            instance_path=str(instance_dir),
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
                "SECRET_KEY": "submission-integrity-test",
            },
        )

        self.client = self.app.test_client()

        self.create_dataset()

        # Establish genuine automatic inactivity.
        with self.frozen_time(INACTIVITY_TIME):
            response = self.client.get("/submit")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.membership()["active_in_cycle"])

        self.assertEqual(
            self.event_types(),
            ["auto_inactive"],
        )

    def frozen_time(self, as_of=SUBMISSION_TIME):
        return freeze_time(
            as_of,
            "datetime.datetime",
            "src.main.datetime",
            "src.ui.app.datetime",
        )

    def write_rows(self, filename, rows):
        save_list(
            str(self.data_dir / filename),
            rows,
        )

    def read_rows(self, filename):
        return load_list(
            str(self.data_dir / filename)
        )

    def membership(self):
        return self.read_rows("memberships.json")[0]

    def event_types(self):
        return [
            row["event_type"]
            for row in self.read_rows("membership_events.json")
        ]

    def create_dataset(self):
        joined_at = datetime(
            2027, 1, 3, 12, 0, tzinfo=BERLIN
        ).isoformat()

        self.write_rows("cycles.json", [{
            "cycle_id": CYCLE_ID,
            "name": "Winter 2027",
            "start_day": "2027-01-04",
            "end_day": "2027-01-17",
            "created_at": joined_at,
        }])

        self.write_rows("participants.json", [{
            "participant_id": PARTICIPANT_ID,
            "first_name": "Test",
            "last_name": "Participant",
            "created_at": joined_at,
            "archived": False,
        }])

        self.write_rows("memberships.json", [{
            "cycle_id": CYCLE_ID,
            "participant_id": PARTICIPANT_ID,
            "active_in_cycle": True,
            "joined_at": joined_at,
            "left_at": None,
            "inactive_reason": None,
            "inactive_effective_score_day": None,
        }])

        for filename in (
            "submissions.json",
            "corrections.json",
            "membership_events.json",
            "system_events.json",
        ):
            self.write_rows(filename, [])

    def post_submission(self, follow_redirects=False):
        return self.client.post(
            "/submit",
            data={
                "participant_id": PARTICIPANT_ID,
                "points": "4",
            },
            follow_redirects=follow_redirects,
        )

    def cli_args(self):
        return Namespace(
            cycle_id=CYCLE_ID,
            participant_id=PARTICIPANT_ID,
            points="4",
            submitted_at=SUBMISSION_TIME.isoformat(),
        )

    def assert_single_submission(self, source):
        submissions = self.read_rows("submissions.json")

        self.assertEqual(len(submissions), 1)
        self.assertEqual(submissions[0]["points"], 4)
        self.assertEqual(submissions[0]["source"], source)

    def assert_reactivation_reconciled(self):
        self.assertTrue(self.membership()["active_in_cycle"])

        self.assertEqual(
            self.event_types(),
            [
                "auto_inactive",
                "auto_reactivate_submission",
            ],
        )

    def test_ui_failed_submission_write_does_not_report_success(self):
        with self.frozen_time(), patch(
            "src.gymchallenge.storage_json.os.replace",
            side_effect=OSError("Simulated storage failure"),
        ), self.assertLogs(self.app.logger, level="ERROR"):
            response = self.post_submission()

        self.assertEqual(response.status_code, 503)

        html = response.get_data(as_text=True)

        self.assertIn("Score could not be recorded.", html)

        self.assertNotIn(
            "Score submitted successfully.",
            html,
        )

        self.assertEqual(
            self.read_rows("submissions.json"),
            [],
        )

        self.assertFalse(self.membership()["active_in_cycle"])

        self.assertEqual(
            self.event_types(),
            ["auto_inactive"],
        )

    def test_ui_reconciliation_failure_preserves_success_receipt(self):
        with self.frozen_time(), patch(
            "src.ui.routes.participant_routes.reconcile_cycle_lifecycle",
            side_effect=OSError("Simulated reconciliation failure"),
        ), self.assertLogs(self.app.logger, level="ERROR"):
            response = self.post_submission(
                follow_redirects=True
            )

        self.assertEqual(response.status_code, 200)

        html = response.get_data(as_text=True)

        self.assertIn("Score submitted successfully.", html)

        self.assertIn(
            "You do not need to resubmit your score.",
            html,
        )

        self.assert_single_submission("ui")

        self.assertFalse(self.membership()["active_in_cycle"])

        # Retry through normal application access after recovery.
        with self.frozen_time():
            response = self.client.get("/submit")

        self.assertEqual(response.status_code, 200)

        self.assert_reactivation_reconciled()
        self.assert_single_submission("ui")

    def test_ui_success_parameter_cannot_create_false_receipt(self):
        with self.frozen_time(), patch(
            "src.ui.routes.participant_routes.reconcile_cycle_lifecycle",
            side_effect=OSError("Simulated reconciliation failure"),
        ), self.assertLogs(self.app.logger, level="ERROR"):
            response = self.client.get("/submit?success=1")

        self.assertEqual(response.status_code, 503)

        html = response.get_data(as_text=True)

        self.assertNotIn(
            "Score submitted successfully.",
            html,
        )

        self.assertEqual(
            self.read_rows("submissions.json"),
            [],
        )

    def test_partial_lifecycle_persistence_recovers_idempotently(self):
        with self.frozen_time(), patch(
            "src.gymchallenge.lifecycle_service.save_list",
            side_effect=OSError("Simulated membership write failure"),
        ), self.assertLogs(self.app.logger, level="ERROR"):
            response = self.post_submission(
                follow_redirects=True
            )

        self.assertEqual(response.status_code, 200)
        self.assert_single_submission("ui")

        # Event was persisted, but membership update failed.
        self.assertEqual(
            self.event_types(),
            [
                "auto_inactive",
                "auto_reactivate_submission",
            ],
        )

        self.assertFalse(self.membership()["active_in_cycle"])

        with self.frozen_time():
            self.assertEqual(
                self.client.get("/submit").status_code,
                200,
            )

            duplicate = self.post_submission(
                follow_redirects=True
            )

            self.assertIn(
                "already been recorded",
                duplicate.get_data(as_text=True),
            )

            self.client.get("/submit")

        self.assert_reactivation_reconciled()
        self.assert_single_submission("ui")

    def test_cli_failed_submission_write_does_not_report_success(self):
        stdout = StringIO()

        with self.frozen_time(), patch(
            "src.gymchallenge.storage_json.os.replace",
            side_effect=OSError("Simulated storage failure"),
        ), redirect_stdout(stdout), self.assertLogs(
            "src.main", level="ERROR"
        ):
            with self.assertRaisesRegex(
                ValueError,
                "Submission could not be recorded",
            ):
                cmd_submission_add(self.cli_args())

        self.assertNotIn(
            "Added submission:",
            stdout.getvalue(),
        )

        self.assertEqual(
            self.read_rows("submissions.json"),
            [],
        )

        self.assertFalse(self.membership()["active_in_cycle"])

        self.assertEqual(
            self.event_types(),
            ["auto_inactive"],
        )

    def test_cli_reconciliation_failure_reports_persisted_success(self):
        stdout = StringIO()
        stderr = StringIO()

        with self.frozen_time(), patch(
            "src.main.reconcile_cycle_lifecycle",
            side_effect=OSError("Simulated reconciliation failure"),
        ), redirect_stdout(stdout), redirect_stderr(
            stderr
        ), self.assertLogs("src.main", level="ERROR"):
            result = cmd_submission_add(self.cli_args())

        self.assertEqual(result, 0)

        self.assertIn(
            "Added submission:",
            stdout.getvalue(),
        )

        self.assertIn(
            "Submission was recorded successfully",
            stderr.getvalue(),
        )

        self.assertIn(
            "Do not resubmit",
            stderr.getvalue(),
        )

        self.assert_single_submission("manual")

        self.assertFalse(self.membership()["active_in_cycle"])

        with self.frozen_time():
            response = self.client.get("/submit")

        self.assertEqual(response.status_code, 200)

        self.assert_reactivation_reconciled()
        self.assert_single_submission("manual")


if __name__ == "__main__":
    unittest.main()
