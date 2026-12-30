"""Tests for shared membership enrollment and cycle visibility."""

import tempfile
import unittest

from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.cycle_timeline import CycleIntegrityError
from src.gymchallenge.membership_service import (
    MembershipEnrollmentError,
    record_membership,
)
from src.gymchallenge.storage_json import load_list, save_list
from src.main import cmd_membership_add
from src.ui.app import create_app
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
NOW = datetime(2026, 3, 10, 21, tzinfo=BERLIN)


def cycle_row(cycle_id, start, end):
    return {
        "cycle_id": cycle_id,
        "name": cycle_id,
        "start_day": start,
        "end_day": end,
        "created_at": "2026-03-01T10:00:00+01:00",
    }


class TestMembershipService(unittest.TestCase):

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)

        path_patch = patch(
            "src.gymchallenge.membership_service.data_path",
            side_effect=lambda name: str(self.root / name),
        )

        path_patch.start()
        self.addCleanup(path_patch.stop)

        self.cycles = [
            cycle_row("past", "2026-03-01", "2026-03-05"),
            cycle_row("current", "2026-03-06", "2026-03-15"),
            cycle_row("future", "2026-03-16", "2026-03-25"),
        ]

        save_list(
            self.root / "cycles.json",
            self.cycles,
        )

        save_list(
            self.root / "participants.json",
            [
                {
                    "participant_id": "p1",
                    "first_name": "Luke",
                    "last_name": "Walker",
                    "archived": False,
                },
                {
                    "participant_id": "p2",
                    "first_name": "Jane",
                    "last_name": "Smith",
                    "archived": True,
                },
            ],
        )

        save_list(self.root / "memberships.json", [])
        save_list(self.root / "system_events.json", [])

        self.app = create_app(test_config={"GYM_TIMEZONE": "UTC", "TESTING": True})
        self.app.config["TESTING"] = True
        self.app.config["GYM_TIMEZONE"] = "Europe/Berlin"

        self.client = self.app.test_client()

    def enroll(
        self,
        cycle_id="current",
        participant_id="p1",
        joined_at=NOW,
    ):
        return record_membership(
            cycle_id=cycle_id,
            participant_id=participant_id,
            joined_at=joined_at,
            tz=BERLIN,
        )

    def stored_memberships(self):
        return load_list(
            self.root / "memberships.json"
        )

    def assert_rejected(self, expected_code, **kwargs):
        original = self.stored_memberships()

        with self.assertRaises(
            MembershipEnrollmentError
        ) as context:
            self.enroll(**kwargs)

        self.assertEqual(
            context.exception.code,
            expected_code,
        )

        self.assertEqual(
            self.stored_memberships(),
            original,
        )

    def test_enrolls_into_planned_cycle(self):
        row = self.enroll(cycle_id="future")

        self.assertEqual(row["cycle_id"], "future")
        self.assertTrue(row["active_in_cycle"])
        self.assertEqual(row["joined_at"], NOW.isoformat())
        self.assertEqual(self.stored_memberships(), [row])

    def test_enrolls_into_active_cycle(self):
        row = self.enroll()

        self.assertEqual(row["cycle_id"], "current")
        self.assertEqual(row["participant_id"], "p1")
        self.assertTrue(row["active_in_cycle"])
        self.assertIsNone(row["left_at"])
        self.assertIsNone(row["inactive_reason"])
        self.assertIsNone(row["inactive_effective_score_day"])
        self.assertEqual(self.stored_memberships(), [row])

    def test_rejects_closed_cycle(self):
        self.assert_rejected(
            "cycle_closed",
            cycle_id="past",
        )

    def test_rejects_enrollment_at_cycle_closure(self):
        self.assert_rejected(
            "cycle_closed",
            joined_at=datetime(
                2026, 3, 16, 12,
                tzinfo=BERLIN,
            ),
        )

    def test_rejects_unknown_cycle(self):
        self.assert_rejected(
            "cycle_not_found",
            cycle_id="unknown",
        )

    def test_rejects_unknown_participant(self):
        self.assert_rejected(
            "participant_not_found",
            participant_id="unknown",
        )

    def test_rejects_archived_participant(self):
        self.assert_rejected(
            "participant_archived",
            participant_id="p2",
        )

    def test_rejects_duplicate_membership(self):
        self.enroll()

        self.assert_rejected(
            "duplicate_membership",
        )

        self.assertEqual(
            len(self.stored_memberships()),
            1,
        )

    def test_rejects_missing_identifiers(self):
        for kwargs in (
            {"cycle_id": ""},
            {"participant_id": ""},
            {"participant_id": "   "},
        ):
            with self.subTest(kwargs=kwargs):
                self.assert_rejected(
                    "missing_fields",
                    **kwargs,
                )

    def test_rejects_naive_timestamp(self):
        self.assert_rejected(
            "invalid_timestamp",
            joined_at=datetime(2026, 3, 10, 21),
        )

    def test_rejects_ambiguous_active_cycles(self):
        save_list(
            self.root / "cycles.json",
            self.cycles + [
                cycle_row(
                    "overlapping",
                    "2026-03-08",
                    "2026-03-20",
                ),
            ],
        )

        with self.assertRaises(CycleIntegrityError):
            self.enroll()

        self.assertEqual(
            self.stored_memberships(),
            [],
        )

    def test_cli_and_ui_share_enrollment_service(self):
        with freeze_time(
            NOW,
            "src.main.datetime",
            "src.ui.routes.admin_routes.datetime",
        ), patch(
            "src.main.RUNTIME_TZ",
            BERLIN,
        ):
            result = cmd_membership_add(
                SimpleNamespace(
                    cycle_id="current",
                    participant_id="p1",
                )
            )

            response = self.client.post(
                "/admin/memberships",
                data={
                    "cycle_id": "future",
                    "participant_id": "p1",
                },
            )

        self.assertEqual(result, 0)
        self.assertEqual(response.status_code, 302)

        memberships = self.stored_memberships()

        self.assertEqual(len(memberships), 2)
        self.assertEqual(
            {row["cycle_id"] for row in memberships},
            {"current", "future"},
        )

    def test_ui_rejects_direct_closed_cycle_enrollment(self):
        with freeze_time(
            NOW,
            "src.ui.routes.admin_routes.datetime",
        ):
            response = self.client.post(
                "/admin/memberships",
                data={
                    "cycle_id": "past",
                    "participant_id": "p1",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.stored_memberships(), [])

        with self.client.session_transaction() as session:
            self.assertIn(
                (
                    "error",
                    "Cannot enroll participants in a closed cycle.",
                ),
                session["_flashes"],
            )

    def test_ui_preserves_historical_filter_choices(self):
        choices = [
            {
                "cycle_id": "past",
                "name": "Historical",
                "status_label": "Closed",
            },
            {
                "cycle_id": "current",
                "name": "Current",
                "status_label": "Active",
            },
            {
                "cycle_id": "future",
                "name": "Future",
                "status_label": "Planned",
            },
        ]

        with patch(
            "src.ui.routes.admin_routes._reconcile_started_cycles",
        ), patch(
            "src.ui.routes.admin_routes.get_memberships_for_list",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.get_participant_choices",
            return_value=[],
        ), patch(
            "src.ui.routes.admin_routes.get_cycles_for_list",
            return_value=choices,
        ):
            response = self.client.get("/admin/memberships")

        self.assertEqual(response.status_code, 200)

        html = response.data.decode("utf-8")

        filter_dropdown = html.split(
            '<select id="membership_filter"',
            1,
        )[1].split("</select>", 1)[0]

        enrollment_dropdown = html.split(
            '<select id="cycle_id"',
            1,
        )[1].split("</select>", 1)[0]

        for cycle_id in ("past", "current", "future"):
            self.assertIn(
                f'value="{cycle_id}"',
                filter_dropdown,
            )

        self.assertNotIn(
            'value="past"',
            enrollment_dropdown,
        )

        for cycle_id in ("current", "future"):
            self.assertIn(
                f'value="{cycle_id}"',
                enrollment_dropdown,
            )


if __name__ == "__main__":
    unittest.main()
