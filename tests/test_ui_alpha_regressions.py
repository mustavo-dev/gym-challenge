"""UI regression tests for alpha-discovered failures."""

import unittest
from tests.helpers import submission_storage_loader
from types import SimpleNamespace
from unittest.mock import patch
from dataclasses import replace
from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.archive_timeline import ArchiveIntegrityError
from src.gymchallenge.models import Cycle, Membership, Submission
from src.gymchallenge.report_service import ReportPeriod, ReportResult
from src.gymchallenge.scoring_engine import compute_daily_scores
from src.ui.app import create_app

from tests.helpers import freeze_time

BERLIN=ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="spring26",
    name="Spring 2026",
    start_day=date(2026, 3, 10),
    end_day=date(2026, 3, 30),
    created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
)

TEST_MEMBERSHIP = Membership(
    cycle_id="spring26",
    participant_id="walker-luke-01",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 10, 20, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

class UiAlphaRegressionTests(unittest.TestCase):
    """Regression coverage for Flask request paths exposed by alpha."""

    def setUp(self) -> None:
        self.app = create_app(test_config={"GYM_TIMEZONE": "UTC", "TESTING": True})
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        lifecycle_patch = patch(
            "src.ui.routes.participant_routes.reconcile_cycle_lifecycle",
            return_value=[],
        )
        self.mock_reconcile_lifecycle = lifecycle_patch.start()
        self.addCleanup(lifecycle_patch.stop)

        report_lifecycle_patch = patch(
            "src.gymchallenge.report_service.reconcile_cycle_lifecycle",
            return_value=[],
        )
        self.mock_reconcile_report_lifecycle = report_lifecycle_patch.start()
        self.addCleanup(report_lifecycle_patch.stop)

    def test_submit_rejects_invalid_window_when_score_day_is_none(self) -> None:
        """An invalid scoring-window submission must not be written to storage."""
        fake_now = datetime(2026, 3, 16, 12, 00, tzinfo=BERLIN)
        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        context = {
            "submit_enabled": True,
            "active_cycle": TEST_CYCLE,
            "participant_choices": [
                {"participant_id": "walker-luke-01"},
            ],
            "cycles": [TEST_CYCLE],
            "memberships": [TEST_MEMBERSHIP],
            "submit_message": "",
        }

        with freeze_time(
            fake_now,
            "datetime.datetime",
        ), patch(
            "src.ui.routes.participant_routes.get_submit_page_context",
            return_value=context,
        ), patch(
            "src.gymchallenge.submission_service.data_path",
            side_effect=lambda filename: f"/tmp/{filename}",
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="sub-001",
        ) as mock_new_submission_id, patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row:
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "walker-luke-01",
                    "points": "3",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_new_submission_id.assert_not_called()
        mock_append_row.assert_not_called()

    def test_submit_rejects_departed_participant(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row, patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_lifecycle, patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), freeze_time(
            fake_now,
            "datetime.datetime",
            "src.ui.services.submit_ui_service.datetime",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p2",
                    "points": "3",
                },
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 302)
        mock_append_row.assert_not_called()
        mock_lifecycle.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Selected participant is not eligible to submit for the active cycle."),
                session.get("_flashes", []),
            )

    def test_submit_uses_consistent_timestamp(self):
        service_now = datetime(2026, 3, 5, 20, 29, 59, tzinfo=BERLIN)
        request_now = datetime(2026, 3, 5, 20, 30, 1, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row, patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_lifecycle, patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), freeze_time(
            request_now,
            "datetime.datetime",
        ), freeze_time(
            service_now,
            "src.ui.services.submit_ui_service.datetime",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p2",
                    "points": "3",
                },
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 302)
        mock_append_row.assert_not_called()
        mock_lifecycle.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Selected participant is not eligible to submit for the active cycle."),
                session.get("_flashes", []),
            )

    def test_submit_records_authoritative_timestamp(self):
        service_now = datetime(2026, 3, 5, 20, 29, 59, tzinfo=BERLIN)
        request_now = datetime(2026, 3, 5, 20, 30, 1, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 5, 20, 30, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row, patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_lifecycle, patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), freeze_time(
            request_now,
            "datetime.datetime",
        ), freeze_time(
            service_now,
            "src.ui.services.submit_ui_service.datetime",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p1",
                    "points": "3",
                },
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 302)
        mock_append_row.assert_called_once()
        mock_lifecycle.assert_called_once()

        recorded_row = mock_append_row.call_args.args[1]

        self.assertEqual(recorded_row["participant_id"], "p1")
        self.assertEqual(recorded_row["cycle_id"], "c1")
        self.assertEqual(recorded_row["points"], 3)
        self.assertEqual(recorded_row["submitted_at"], request_now.isoformat())

    def test_submit_rejects_duplicate_submission(self):
        request_now = datetime(2026, 3, 5, 9, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 4, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row, patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_lifecycle, patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[existing_submission],
        ), freeze_time(
            request_now,
            "datetime.datetime",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p1",
                    "points": "3",
                },
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 302)
        mock_append_row.assert_not_called()
        mock_lifecycle.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "A submission for this participant has already been recorded for the current score day."),
                session.get("_flashes", []),
            )

    def test_correction_rejects_non_member_for_matching_cycle(self) -> None:
        """A correction must not be written for a participant outside the cycle."""
        cycle = Cycle(
            cycle_id="spring26",
            name="Spring 2026",
            start_day=date(2026, 3, 10),
            end_day=date(2026, 3, 30),
            created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
        )

        with patch(
            "src.ui.routes.admin_routes.find_cycle_id_for_score_day",
            return_value="spring26",
        ), patch(
            "src.ui.routes.admin_routes.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.load_cycles",
            return_value=[cycle],
        ),patch(
            "src.gymchallenge.id_ops.new_correction_id",
            return_value="cor-001",
        ) as mock_new_correction_id, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append_row, patch(
            "src.gymchallenge.correction_service.data_path",
            return_value="/tmp/corrections.json",
        ) as mock_service_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="cor-001",
        ) as mock_service_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_service_append_row:
            response = self.client.post(
                "/admin/corrections",
                data={
                    "participant_id": "frank-test-01",
                    "score_day": "2026-03-17",
                    "new_points": "2",
                    "reason": "alpha regression",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_new_correction_id.assert_not_called()
        mock_append_row.assert_not_called()
        mock_service_data_path.assert_not_called()
        mock_service_new_correction_id.assert_not_called()
        mock_service_append_row.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Participant is not a member of the specified cycle."),
                session["_flashes"],
            )

    def test_correction_rejects_open_score_day(self) -> None:
        cycle = Cycle(
            cycle_id="spring26",
            name="Spring 2026",
            start_day=date(2026, 3, 10),
            end_day=date(2026, 3, 30),
            created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
        )

        membership = Membership(
            cycle_id="spring26",
            participant_id="frank-test-01",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 10, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        fake_now = datetime(2026, 3, 18, 11, 59, tzinfo=BERLIN)

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.find_cycle_id_for_score_day",
            return_value="spring26",
        ), patch(
            "src.ui.routes.admin_routes.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[
                {
                    "cycle_id": "spring26",
                    "participant_id": "frank-test-01",
                }
            ],
        ), patch(
            "src.ui.routes.admin_routes.load_cycles",
            return_value=[cycle],
        ),patch(
            "src.gymchallenge.id_ops.new_correction_id",
            return_value="cor-001",
        ) as mock_new_correction_id, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append_row, patch(
            "src.gymchallenge.correction_service.data_path",
            return_value="/tmp/corrections.json",
        ) as mock_service_data_path, patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="cor-001",
        ) as mock_service_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_service_append_row, patch(
            "src.ui.routes.admin_routes.load_memberships",
            return_value=[membership]
        ):
            response = self.client.post(
                "/admin/corrections",
                data={
                    "participant_id": "frank-test-01",
                    "score_day": "2026-03-17",
                    "new_points": "2",
                    "reason": "alpha regression",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_new_correction_id.assert_not_called()
        mock_append_row.assert_not_called()
        mock_service_data_path.assert_not_called()
        mock_service_new_correction_id.assert_not_called()
        mock_service_append_row.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Corrections may only be applied to completed score days."),
                session["_flashes"],
            )

    def test_correction_records_valid_correction(self) -> None:
        cycle = Cycle(
            cycle_id="spring26",
            name="Spring 2026",
            start_day=date(2026, 3, 10),
            end_day=date(2026, 3, 30),
            created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
        )

        membership = Membership(
            cycle_id="spring26",
            participant_id="frank-test-01",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 10, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        fake_now = datetime(2026, 3, 18, 12, 00, tzinfo=BERLIN)

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        expected_row = dict(
            correction_id="cor-001",
            cycle_id="spring26",
            participant_id="frank-test-01",
            score_day="2026-03-17",
            new_points=int(2),
            reason="alpha regression",
            created_at=fake_now.isoformat(),
            admin="test-admin",
        )

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.find_cycle_id_for_score_day",
            return_value="spring26",
        ), patch(
            "src.ui.routes.admin_routes.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[
                {
                    "cycle_id": "spring26",
                    "participant_id": "frank-test-01",
                }
            ],
        ), patch(
            "src.ui.routes.admin_routes.load_cycles",
            return_value=[cycle],
        ),patch(
            "src.gymchallenge.id_ops.new_correction_id",
            return_value="cor-001",
        ) as mock_new_correction_id, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append_row, patch(
            "src.gymchallenge.correction_service.data_path",
            side_effect=lambda filename: (
                "/tmp/corrections.json"
                if filename == "corrections.json"
                else filename
            ),
        ) as mock_service_data_path, patch(
            "src.gymchallenge.correction_service.load_list",
            side_effect=lambda filename: {
                "participants.json": [
                    {
                        "participant_id": "frank-test-01",
                        "archived": False,
                    }
                ],
                "system_events.json": [],
            }[filename],
        ), patch(
            "src.gymchallenge.correction_service.new_correction_id",
            return_value="cor-001",
        ) as mock_service_new_correction_id, patch(
            "src.gymchallenge.correction_service.append_row",
        ) as mock_service_append_row, patch(
            "src.ui.routes.admin_routes.load_memberships",
            return_value=[membership]
        ), patch(
            "src.ui.routes.admin_routes.get_admin_actor_name",
            return_value="test-admin",
        ):
            response = self.client.post(
                "/admin/corrections",
                data={
                    "participant_id": "frank-test-01",
                    "score_day": "2026-03-17",
                    "new_points": "2",
                    "reason": "alpha regression",
                },
            )

        self.assertEqual(response.status_code, 302)

        mock_new_correction_id.assert_not_called()
        mock_append_row.assert_not_called()

        self.assertEqual(
            [
                invocation.args[0]
                for invocation in
                mock_service_data_path.call_args_list
            ],
            [
                "participants.json",
                "system_events.json",
                "corrections.json",
            ],
        )
        mock_service_new_correction_id.assert_called_once_with()
        mock_service_append_row.assert_called_once_with(
            "/tmp/corrections.json",
            expected_row,
        )

        with self.client.session_transaction() as session:
            self.assertIn(
                ("success", "Correction added for participant."),
                session["_flashes"],
            )

    def test_leaderboard_report_exports_standard_csv(self) -> None:
        """Leaderboard CSV should use the standard four-column format"""
        from datetime import date

        expected_result = ReportResult(
            cycle_id="spring26",
            period=ReportPeriod(
                start_day=date(2026, 3, 10),
                end_day=date(2026, 3, 16),
                last_completed_day=date(2026, 3, 15),
            ),
            leaderboard=[("walker-luke-01", 9)],
            display_name_map={"walker-luke-01": "Walker, Luke"},
        )

        fake_now = datetime(2026, 3, 16, 22, 00, tzinfo=BERLIN)

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.generate_cycle_report",
            autospec=True,
            return_value=expected_result,
        )as mock_generate:
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "spring26",
                    "report_type": "leaderboard",
                },
            )

        mock_generate.assert_called_once_with(
            cycle_id="spring26",
            as_of=fake_now,
            tz=BERLIN,
            include_inactive=False,
        )
        self.assertEqual(response.status_code, 200)
        csv_text = response.data.decode("utf-8")
        header = csv_text.splitlines()[0]
        self.assertEqual(header, "Rank,Participant ID,Display Name,Total Points")
        self.assertIn('1,walker-luke-01,"Walker, Luke",9', csv_text)
        self.assertEqual(response.mimetype, "text/csv")
        self.assertEqual(response.headers["Content-Disposition"], "attachment; filename=leaderboard_spring26.csv")

    def test_report_handles_service_value_error(self) -> None:
        with patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.generate_cycle_report",
            autospec=True,
            side_effect=ValueError("Cycle not found"),
        ):
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "missing-cycle",
                    "report_type": "leaderboard",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, "/admin/reports")
        with self.client.session_transaction() as session:
            self.assertIn(("error", "Cycle not found"), session["_flashes"])

    def test_leaderboard_report_excludes_archived_participants(self) -> None:
        """Leaderboard CSV should exclude archived participants."""
        from datetime import date

        active_membership = replace(TEST_MEMBERSHIP, participant_id="smith-jane-01")

        participant_rows = [
            {
                "participant_id":"walker-luke-01",
                "first_name": "Luke",
                "last_name": "Walker",
                "archived": True,
            },
            {
                "participant_id": "smith-jane-01",
                "first_name": "Jane",
                "last_name": "Smith",
                "archived": False,
            }
        ]

        fake_now = datetime(2026, 3, 11, 22, 00, tzinfo=BERLIN)

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            side_effect= lambda path: participant_rows if path == "participants.json" else []
        ), patch(
            "src.gymchallenge.report_service.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.report_service.load_memberships",
            return_value=[TEST_MEMBERSHIP, active_membership],
        ):
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "spring26",
                    "report_type": "leaderboard",
                },
            )

        self.assertEqual(response.status_code, 200)
        csv_text = response.data.decode("utf-8")
        self.assertEqual(csv_text.splitlines(), [
            'Rank,Participant ID,Display Name,Total Points',
            '1,smith-jane-01,"Smith, Jane",-3'])

    def test_active_cycle_report_uses_elapsed_days_only(self) -> None:
        """Active-cycle leaderboard reports should stop at the current score day."""

        fake_now = datetime(2026, 3, 16, 21, 0, tzinfo=BERLIN)

        participant_rows = [
            {
                "participant_id": "walker-luke-01",
                "first_name": "Luke",
                "last_name": "Walker",
                "archived": False,
            }
        ]

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="spring26",
                participant_id="walker-luke-01",
                submitted_at=datetime(2026, 3, 13, 20, 30, tzinfo=BERLIN),
                points=5,
                source="ui",
            ),
            Submission(
                submission_id="s2",
                cycle_id="spring26",
                participant_id="walker-luke-01",
                submitted_at=datetime(2026, 3, 16, 20, 30, tzinfo=BERLIN),
                points=5,
                source="ui",
            )
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            side_effect= lambda path: participant_rows if path == "participants.json" else [],
        ), patch(
            "src.gymchallenge.report_service.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.report_service.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.gymchallenge.report_service.load_submissions",
            return_value=submissions
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ):
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "spring26",
                    "report_type": "leaderboard",
                },
            )

        self.assertEqual(response.status_code, 200)
        csv_text = response.data.decode("utf-8")
        self.assertEqual(csv_text.splitlines(), [
            'Rank,Participant ID,Display Name,Total Points',
            '1,walker-luke-01,"Walker, Luke",-5'])

    def test_admin_submissions_page_displays_score_day(self) -> None:
        """Admin submissions page should render the derived score day."""
        with patch(
            "src.ui.routes.admin_routes.get_submissions_for_list",
            return_value=[
                {
                    "submission_id": "sub-001",
                    "participant_id": "alpha-01",
                    "display_name": "Alpha",
                    "show_participant_id": False,
                    "submitted_display": "2026-03-16 08:05+01:00",
                    "submitted_at_raw": "2026-03-16T08:05:00+01:00",
                    "score_day": "2026-03-15",
                    "points": 3,
                    "source": "ui",
                }
            ],
        ), patch(
            "src.ui.routes.admin_routes.filter_and_sort_submissions_for_view",
            side_effect=lambda submissions, participant_id, points_value, sort_value: submissions,
        ), patch(
            "src.ui.routes.admin_routes.get_participant_choices",
            return_value=[],
        ):
            response = self.client.get("/admin/submissions")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn("2026-03-15", html)

    def test_submit_success_page_shows_human_readable_recorded_timestamp(self) -> None:
        """Successful submit flow should show the recorded timestamp in human-readable form."""
        from datetime import date, datetime
        from zoneinfo import ZoneInfo

        context = {
            "submit_enabled": True,
            "active_cycle": TEST_CYCLE,
            "cycles": [TEST_CYCLE],
            "memberships": [TEST_MEMBERSHIP],
            "participant_choices": [
                {"participant_id": "walker-luke-01", "display_name": "Luke Walker"},
            ],
            "submit_message": "",
        }

        fake_now = datetime(2026, 3, 16, 8, 5, tzinfo=ZoneInfo("Europe/Berlin"))

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "datetime.datetime",
        ), patch(
            "src.ui.routes.participant_routes.get_submit_page_context",
            return_value=context,
        ), patch(
            "src.gymchallenge.submission_service.data_path",
            side_effect=lambda filename: f"/tmp/{filename}",
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="sub-001",
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ), patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "walker-luke-01",
                    "points": "3",
                },
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn("Recorded at: 2026-03-16 08:05 CET", html)

    def test_corrections_page_filters_participant_choices_by_score_day_cycle(self) -> None:
        """Corrections page should only offer members of the score day's cycle."""
        cycle_rows = [{
            "cycle_id": TEST_CYCLE.cycle_id,
            "name": TEST_CYCLE.name,
            "start_day": TEST_CYCLE.start_day.isoformat(),
            "end_day": TEST_CYCLE.end_day.isoformat(),
            "created_at": TEST_CYCLE.created_at.isoformat(),
        }]

        membership_rows = [
            {
                "cycle_id": cycle_id,
                "participant_id": participant_id,
                "active_in_cycle": True,
                "joined_at": TEST_MEMBERSHIP.joined_at.isoformat(),
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }
            for cycle_id, participant_id in (
                ("spring26", "member-01"),
                ("other26", "outsider-01"),
            )
        ]

        with freeze_time(
            datetime(2026, 3, 18, 15, tzinfo=BERLIN),
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.get_corrections_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.get_participant_choices",
            return_value=[
                {"participant_id": "member-01", "display_name": "Member One"},
                {"participant_id": "outsider-01", "display_name": "Outsider One"},
            ],
        ), patch(
            "src.ui.routes.admin_routes.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            side_effect=[cycle_rows, membership_rows],
        ):
            response = self.client.get("/admin/corrections?score_day=2026-03-17")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn("Member One", html)
        self.assertNotIn("Outsider One", html)

    def test_corrections_page_preserves_score_day_and_shows_filter_form(self) -> None:
        """Corrections page should preserve score_day and provide a GET filter path."""
        with patch(
            "src.ui.routes.admin_routes.get_corrections_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.get_participant_choices",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[],
        ):
            response = self.client.get("/admin/corrections?score_day=2026-03-17")

        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn('method="get"', html)
        self.assertIn('value="2026-03-17"', html)
        self.assertIn("Load Eligible Participants", html)

    def test_submit_success_uses_configured_gym_timezone(self) -> None:
        """Submit success message should use the configured gym timezone."""
        fake_now = datetime(2026, 3, 16, 8, 5, tzinfo=ZoneInfo("America/New_York"))

        self.app.config["GYM_TIMEZONE"] = "America/New_York"

        context = {
            "submit_enabled": True,
            "active_cycle": TEST_CYCLE,
            "cycles": [TEST_CYCLE],
            "memberships": [TEST_MEMBERSHIP],
            "participant_choices": [
                {"participant_id": "walker-luke-01", "display_name": "Luke Walker"},
            ],
            "submit_message": "",
        }

        with freeze_time(
            fake_now,
            "datetime.datetime",
        ), patch(
            "src.ui.routes.participant_routes.get_submit_page_context",
            return_value=context,
        ), patch(
            "src.gymchallenge.submission_service.data_path",
            side_effect=lambda filename: f"/tmp/{filename}",
        ), patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[],
        ), patch(
            "src.gymchallenge.submission_service.new_submission_id",
            return_value="sub-001",
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ), patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "walker-luke-01",
                    "points": "3",
                },
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        html = response.data.decode("utf-8")
        self.assertIn("Recorded at: 2026-03-16 08:05 EDT", html)

    def test_active_cycle_report_uses_configured_gym_timezone(self) -> None:
        """Active-cycle report cutoff should use configured gym timezone."""
        fake_now = datetime(2026, 3, 16, 21, 00, tzinfo=ZoneInfo("America/New_York"))

        self.app.config["GYM_TIMEZONE"] = "America/New_York"

        expected_result = ReportResult(
            cycle_id="spring26",
            period=ReportPeriod(
                start_day=date(2026, 3, 10),
                end_day=date(2026, 3, 16),
                last_completed_day=date(2026, 3, 15),
            ),
            leaderboard=[("walker-luke-01", 9)],
            display_name_map={"walker-luke-01": "Walker, Luke"},
        )

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.generate_cycle_report",
            autospec=True,
            return_value=expected_result,
        ) as mock_generate:
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "spring26",
                    "report_type": "leaderboard",
                    "include_inactive": "1",
                },
            )

        self.assertEqual(response.status_code, 200)
        mock_generate.assert_called_once_with(
            cycle_id="spring26",
            as_of=fake_now,
            tz=ZoneInfo("America/New_York"),
            include_inactive=True,
        )
        self.assertEqual(
            mock_generate.call_args.kwargs["as_of"].tzinfo.key,
            "America/New_York",
        )

    def test_submit_rejects_invalid_points(self):
        request_now = datetime(2026, 3, 5, 9, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.gymchallenge.submission_service.append_row",
        ) as mock_append_row, patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
        ) as mock_lifecycle, patch(
            "src.gymchallenge.submission_service.load_list",
            side_effect=submission_storage_loader("p1", "p2", "walker-luke-01"),
        ), patch(
            "src.gymchallenge.submission_service.load_submissions",
            return_value=[],
        ), freeze_time(
            request_now,
            "datetime.datetime",
        ):
            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p1",
                    "points": "6",
                },
                follow_redirects=False,
            )

        self.assertEqual(response.status_code, 302)
        mock_append_row.assert_not_called()
        mock_lifecycle.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Daily score must be between -3 and 5."),
                session.get("_flashes", []),
            )

    def test_leaderboard_report_uses_valid_submissions_only(self) -> None:
        """Leaderboard reports must use only valid historical submissions."""

        invalid_submission = Submission(
            submission_id="s1",
            cycle_id="spring26",
            participant_id="walker-luke-01",
            submitted_at=datetime(2026, 3, 15, 20, 30, tzinfo=BERLIN),
            points=6,
            source="ui",
        )

        valid_submission = Submission(
            submission_id="s2",
            cycle_id="spring26",
            participant_id="walker-luke-01",
            submitted_at=datetime(2026, 3, 15, 21, 00, tzinfo=BERLIN),
            points=3,
            source="ui",
        )

        future_submission = Submission(
            submission_id="s3",
            cycle_id="spring26",
            participant_id="walker-luke-01",
            submitted_at=datetime(2026, 3, 16, 21, 30, tzinfo=BERLIN),
            points=5,
            source="ui",
        )

        participant_rows = [
            {
                "participant_id": "walker-luke-01",
                "first_name": "Luke",
                "last_name": "Walker",
                "archived": False,
            }
        ]

        fake_now = datetime(2026, 3, 16, 21, 0, tzinfo=BERLIN)

        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.gymchallenge.report_service.data_path",
            side_effect=lambda name: name,
        ), patch(
            "src.gymchallenge.report_service.load_list",
            side_effect= lambda path: participant_rows if path == "participants.json" else [],
        ), patch(
            "src.gymchallenge.report_service.load_cycles",
            return_value=[TEST_CYCLE],
        ), patch(
            "src.gymchallenge.report_service.load_memberships",
            return_value=[TEST_MEMBERSHIP],
        ), patch(
            "src.gymchallenge.report_service.load_submissions",
            return_value=[invalid_submission, valid_submission, future_submission]
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ), patch(
            "src.gymchallenge.report_service.compute_daily_scores",
            wraps=compute_daily_scores,
        ) as mock_compute_daily_scores:
            response = self.client.post(
                "/admin/reports",
                data={
                    "cycle_id": "spring26",
                    "report_type": "leaderboard",
                },
            )

        self.assertEqual(response.status_code, 200)
        mock_compute_daily_scores.assert_called_once()
        self.assertEqual(
            mock_compute_daily_scores.call_args.kwargs["submissions"],
            [valid_submission],
        )
        csv_text = response.data.decode("utf-8")
        # Four missed days, one inactive day, and three reactivation points.
        self.assertEqual(csv_text.splitlines(), [
            'Rank,Participant ID,Display Name,Total Points',
            '1,walker-luke-01,"Walker, Luke",-9'])

    def test_lifecycle_processing_delegates_to_shared_service(self):
        from src.ui.routes.participant_routes import (
            _run_auto_inactive_and_reactivate,
        )

        fake_now = datetime(
            2026, 3, 16, 21, 0, tzinfo=BERLIN
        )

        with patch(
            "src.ui.routes.participant_routes.reconcile_cycle_lifecycle",
        ) as mock_reconcile:
            _run_auto_inactive_and_reactivate(
                active_cycle=TEST_CYCLE,
                ui_tz=BERLIN,
                as_of=fake_now,
            )

        mock_reconcile.assert_called_once_with(
            cycle=TEST_CYCLE,
            as_of=fake_now,
            tz=BERLIN,
        )

    def test_submit_page_reconciles_lifecycle_on_access(self):
        fake_now = datetime(2026, 3, 16, 12, 0, tzinfo=BERLIN)
        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        for active_cycle in (TEST_CYCLE, None):
            with self.subTest(active_cycle=active_cycle):
                self.mock_reconcile_lifecycle.reset_mock()

                context = {
                    "submit_enabled": False,
                    "active_cycle": active_cycle,
                    "participant_choices": [],
                    "cycles": [TEST_CYCLE],
                    "memberships": [TEST_MEMBERSHIP],
                    "submit_message": "",
                }

                with freeze_time(
                    fake_now,
                    "datetime.datetime",
                ), patch(
                    "src.ui.routes.participant_routes.get_submit_page_context",
                    return_value=context,
                ):
                    response = self.client.get("/submit")

                self.assertEqual(response.status_code, 200)

                if active_cycle is not None:
                    self.mock_reconcile_lifecycle.assert_called_once_with(
                        cycle=TEST_CYCLE,
                        as_of=fake_now,
                        tz=BERLIN,
                    )
                else:
                    self.mock_reconcile_lifecycle.assert_not_called()

    def test_admin_reconciliation_processes_only_started_cycles(self):
        from src.ui.routes.admin_routes import _reconcile_started_cycles

        fake_now = datetime(2026, 3, 16, 12, 0, tzinfo=BERLIN)

        closed_cycle = replace(
            TEST_CYCLE,
            cycle_id="closed26",
            start_day=date(2026, 2, 1),
            end_day=date(2026, 2, 14),
        )

        planned_cycle = replace(
            TEST_CYCLE,
            cycle_id="planned26",
            start_day=date(2026, 4, 1),
            end_day=date(2026, 4, 14),
        )

        with patch(
            "src.ui.routes.admin_routes.data_path",
            return_value="/tmp/mock.json",
        ), patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.load_cycles",
            return_value=[closed_cycle, TEST_CYCLE, planned_cycle],
        ), patch(
            "src.ui.routes.admin_routes.reconcile_cycle_lifecycle",
        ) as mock_reconcile:
            _reconcile_started_cycles(
                as_of=fake_now,
                tz=BERLIN,
            )

        self.assertEqual(mock_reconcile.call_count, 2)

        mock_reconcile.assert_any_call(
            cycle=closed_cycle,
            as_of=fake_now,
            tz=BERLIN,
        )

        mock_reconcile.assert_any_call(
            cycle=TEST_CYCLE,
            as_of=fake_now,
            tz=BERLIN,
        )

    def test_admin_memberships_reconciles_before_loading_status(self):
        fake_now = datetime(2026, 3, 16, 12, 0, tzinfo=BERLIN)
        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        with freeze_time(
            fake_now,
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.ui.routes.admin_routes._reconcile_started_cycles",
        ) as mock_reconcile, patch(
            "src.ui.routes.admin_routes.get_memberships_for_list",
        ) as mock_memberships, patch(
            "src.ui.routes.admin_routes.get_participant_choices",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=[],
        ):
            def load_memberships_after_reconciliation():
                mock_reconcile.assert_called_once_with(
                    as_of=fake_now,
                    tz=BERLIN,
                )
                return []

            mock_memberships.side_effect = load_memberships_after_reconciliation

            response = self.client.get("/admin/memberships")

        self.assertEqual(response.status_code, 200)
        mock_memberships.assert_called_once_with()

    def test_submit_page_handles_archive_integrity_error(self):
        with patch(
            "src.ui.routes.participant_routes.get_submit_page_context",
            return_value={"active_cycle": TEST_CYCLE},
        ), patch(
            "src.ui.routes.participant_routes._run_auto_inactive_and_reactivate",
            side_effect=ArchiveIntegrityError("Archive history mismatch"),
        ), self.assertLogs(self.app.logger, level="ERROR"):
            response = self.client.get("/submit")

        self.assertEqual(response.status_code, 503)
        self.assertIn(
            "Submissions are temporarily unavailable.",
            response.get_data(as_text=True),
        )

    def test_archive_restore_rejects_inconsistent_history(self):
        stored_data = {
            "participants.json": [
                {
                    "participant_id": "p1",
                    "archived": False,
                }
            ],
            "system_events.json": [
                {
                    "event_id": "archive1",
                    "participant_id": "p1",
                    "event_type": "participant_archived",
                    "created_at": "2026-03-05T13:00:00+01:00",
                    "reason": "Administrative archive",
                    "actor": "test-admin",
                }
            ],
        }

        for action in ["archive", "restore"]:
            with self.subTest(action=action):
                with patch(
                    "src.ui.routes.admin_routes.data_path",
                    side_effect=lambda filename: filename,
                ), patch(
                    "src.ui.routes.admin_routes.load_list",
                    side_effect=lambda path: stored_data[path],
                ), patch(
                    "src.ui.routes.admin_routes.save_list",
                ) as mock_save, patch(
                    "src.ui.routes.admin_routes.append_row",
                ) as mock_append:
                    response = self.client.post(
                        "/admin/system",
                        data={
                            "participant_id": "p1",
                            "action": action,
                            "confirm_archive": "yes",
                        },
                    )

                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.headers["Location"].endswith("/admin/system")
                )

                mock_save.assert_not_called()
                mock_append.assert_not_called()

                with self.client.session_transaction() as session:
                    messages = session.get("_flashes", [])

                    self.assertTrue(
                        any(
                            "Archive history mismatch" in message
                            for category, message in messages
                        )
                    )

if __name__ == "__main__":
    unittest.main()
