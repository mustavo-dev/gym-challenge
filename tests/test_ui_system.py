import unittest

from unittest.mock import patch

from datetime import datetime
from zoneinfo import ZoneInfo

from tests.helpers import freeze_time

from src.ui.app import create_app


class TestUISystem(unittest.TestCase):
    def setUp(self):
        self.app = create_app(test_config={"GYM_TIMEZONE": "UTC", "TESTING": True})
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_system_page_does_not_offer_dataset_reset(self):
        with patch(
            "src.ui.routes.admin_routes.get_all_participant_choices_for_system",
            return_value=[],
        ):
            response = self.client.get("/admin/system")

        self.assertEqual(response.status_code, 200)

        self.assertNotIn(b"reset_dataset", response.data)
        self.assertNotIn(b"Reset Dataset", response.data)

        self.assertIn(b"Archive Participant", response.data)
        self.assertIn(b"Restore Participant", response.data)

    def test_rejects_legacy_dataset_reset_post(self):
        with patch(
            "src.ui.routes.admin_routes.load_list",
        ) as mock_load, patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append:
            response = self.client.post(
                "/admin/system",
                data={
                    "action": "reset_dataset",
                    "reset_confirmation": "RESET",
                },
            )

        self.assertEqual(response.status_code, 302)

        mock_load.assert_not_called()
        mock_save.assert_not_called()
        mock_append.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Unsupported system action."),
                session.get("_flashes", []),
            )

    def test_get_request_cannot_execute_dataset_reset(self):
        with patch(
            "src.ui.routes.admin_routes.get_all_participant_choices_for_system",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save:
            response = self.client.get(
                "/admin/system",
                data={
                    "action": "reset_dataset",
                    "reset_confirmation": "RESET",
                },
            )

        self.assertEqual(response.status_code, 200)
        mock_save.assert_not_called()

    def test_repeated_archive_does_not_persist_duplicate_event(self):
        participants = [
            {"participant_id": "p1", "archived": True}
        ]

        events = [
            {
                "event_id": "e1",
                "event_type": "participant_archived",
                "participant_id": "p1",
                "created_at": "2026-03-01T12:00:00+01:00",
                "actor": "Test Owner",
                "reason": "Original archive",
            }
        ]

        with patch(
            "src.ui.routes.admin_routes.load_list",
            side_effect=[participants, events],
        ), patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append:
            response = self.client.post(
                "/admin/system",
                data={
                    "action": "archive",
                    "participant_id": "p1",
                    "confirm_archive": "yes",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_save.assert_not_called()
        mock_append.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Participant is already archived."),
                session.get("_flashes", []),
            )

    def test_repeated_restore_does_not_persist_duplicate_event(self):
        participants = [
            {"participant_id": "p1", "archived": False}
        ]

        with patch(
            "src.ui.routes.admin_routes.load_list",
            side_effect=[participants, []],
        ), patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append:
            response = self.client.post(
                "/admin/system",
                data={
                    "action": "restore",
                    "participant_id": "p1",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_save.assert_not_called()
        mock_append.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Participant is already restored."),
                session.get("_flashes", []),
            )

    def test_cancelled_archive_does_not_access_storage(self):
        with patch(
            "src.ui.routes.admin_routes.load_list",
        ) as mock_load, patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append:
            response = self.client.post(
                "/admin/system",
                data={
                    "action": "archive",
                    "participant_id": "p1",
                    "confirm_archive": "no",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_load.assert_not_called()
        mock_save.assert_not_called()
        mock_append.assert_not_called()

    def test_archive_and_restore_persist_valid_transitions(self):
        berlin = ZoneInfo("Europe/Berlin")
        now = datetime(2026, 3, 5, 12, 0, tzinfo=berlin)

        archive_event = {
            "event_id": "e1",
            "event_type": "participant_archived",
            "participant_id": "p1",
            "created_at": "2026-03-01T12:00:00+01:00",
            "actor": "Test Owner",
            "reason": "Original archive",
        }

        cases = [
            ("archive", False, [], True, "participant_archived"),
            ("restore", True, [archive_event], False, "participant_restored"),
        ]

        for action, initial, events, expected, event_type in cases:
            with self.subTest(action=action):
                participants = [
                    {"participant_id": "p1", "archived": initial}
                ]

                with freeze_time(
                    now,
                    "src.ui.routes.admin_routes.datetime",
                ), patch(
                    "src.ui.routes.admin_routes.get_ui_timezone",
                    return_value=berlin,
                ), patch(
                    "src.ui.routes.admin_routes.get_admin_actor_name",
                    return_value="Test Owner",
                ), patch(
                    "src.ui.routes.admin_routes.data_path",
                    side_effect=lambda filename: filename,
                ), patch(
                    "src.ui.routes.admin_routes.load_list",
                    side_effect=[participants, events],
                ), patch(
                    "src.ui.routes.admin_routes.save_list",
                ) as mock_save, patch(
                    "src.ui.routes.admin_routes.append_row",
                ) as mock_append:
                    response = self.client.post(
                        "/admin/system",
                        data={
                            "action": action,
                            "participant_id": "p1",
                            "confirm_archive": "yes",
                        },
                    )

                self.assertEqual(response.status_code, 302)

                mock_save.assert_called_once_with(
                    "participants.json",
                    [
                        {
                            "participant_id": "p1",
                            "archived": expected,
                        }
                    ],
                )

                mock_append.assert_called_once()

                path, recorded_event = mock_append.call_args.args

                self.assertEqual(path, "system_events.json")
                self.assertTrue(recorded_event["event_id"])
                self.assertEqual(recorded_event["event_type"], event_type)
                self.assertEqual(recorded_event["participant_id"], "p1")
                self.assertEqual(recorded_event["actor"], "Test Owner")
                self.assertEqual(
                    recorded_event["created_at"],
                    now.isoformat(),
                )

    def test_archive_integrity_error_prevents_storage_changes(self):
        for action in ("archive", "restore"):
            with self.subTest(action=action):
                participants = [
                    {"participant_id": "p1", "archived": True}
                ]

                with patch(
                    "src.ui.routes.admin_routes.load_list",
                    side_effect=[participants, []],
                ), patch(
                    "src.ui.routes.admin_routes.save_list",
                ) as mock_save, patch(
                    "src.ui.routes.admin_routes.append_row",
                ) as mock_append:
                    response = self.client.post(
                        "/admin/system",
                        data={
                            "action": action,
                            "participant_id": "p1",
                            "confirm_archive": "yes",
                        },
                    )

                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    response.location.endswith("/admin/system")
                )

                mock_save.assert_not_called()
                mock_append.assert_not_called()

                with self.client.session_transaction() as session:
                    messages = session.get("_flashes", [])

                    self.assertTrue(
                        any(
                            category == "error"
                            and "Archive history mismatch" in message
                            for category, message in messages
                        )
                    )

    def test_missing_participant_does_not_create_event(self):
        with patch(
            "src.ui.routes.admin_routes.load_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.save_list",
        ) as mock_save, patch(
            "src.ui.routes.admin_routes.append_row",
        ) as mock_append:
            response = self.client.post(
                "/admin/system",
                data={
                    "action": "archive",
                    "participant_id": "missing",
                    "confirm_archive": "yes",
                },
            )

        self.assertEqual(response.status_code, 302)

        mock_save.assert_not_called()
        mock_append.assert_not_called()

        with self.client.session_transaction() as session:
            self.assertIn(
                ("error", "Participant was not found."),
                session.get("_flashes", []),
            )
