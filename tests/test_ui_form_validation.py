"""Regression coverage for AUD-014 form validation."""

import tempfile
import unittest

from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.storage_json import save_list
from src.ui.app import create_app
from tests.helpers import freeze_time


TZ = ZoneInfo("Europe/Berlin")


def at(day, hour=21, minute=0):
    return datetime(
        2026, 3, day, hour, minute, tzinfo=TZ
    )


class FormParser(HTMLParser):
    """Inspect rendered HTML form controls."""

    def __init__(self, html):
        super().__init__()
        self.elements = {}
        self.buttons = []
        self.options = {}
        self.current_select = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)

        element_id = attributes.get("id")

        if element_id:
            self.elements[element_id] = attributes

        if tag == "button":
            self.buttons.append(attributes)

        if tag == "select":
            self.current_select = element_id

            if element_id:
                self.options[element_id] = []

        if tag == "option" and self.current_select:
            self.options[self.current_select].append(
                attributes.get("value")
            )

    def handle_endtag(self, tag):
        if tag == "select":
            self.current_select = None


class TestUIFormValidation(unittest.TestCase):

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)

        self.root = Path(temporary_directory.name)
        self.data_dir = self.root / "data"
        self.data_dir.mkdir()

        root_patch = patch(
            "src.gymchallenge.data_paths.repo_root",
            return_value=str(self.root),
        )

        root_patch.start()
        self.addCleanup(root_patch.stop)

        self.app = create_app(
            instance_path=str(self.root / "instance"),
            test_config={
                "TESTING": True,
                "GYM_TIMEZONE": "Europe/Berlin",
                "SECRET_KEY": "isolated-form-validation-test",
            },
        )

        self.client = self.app.test_client()

        self.write(
            "cycles.json",
            [{
                "cycle_id": "spring26",
                "name": "Spring 2026",
                "start_day": "2026-03-10",
                "end_day": "2026-03-20",
                "created_at": at(10, 19).isoformat(),
            }],
        )

        self.write(
            "participants.json",
            [
                {
                    "participant_id": participant_id,
                    "first_name": first_name,
                    "last_name": "Participant",
                    "created_at": at(10, 18).isoformat(),
                    "archived": archived,
                }
                for participant_id, first_name, archived in (
                    ("p1", "Eligible", False),
                    ("p2", "Late", False),
                    ("p3", "Departed", False),
                    ("p4", "Archived", True),
                    ("p5", "Inactive", False),
                    ("p6", "Nonmember", False),
                )
            ],
        )

        self.write(
            "memberships.json",
            [
                self.membership("p1", at(10, 19)),
                self.membership("p2", at(17, 19)),
                self.membership(
                    "p3",
                    at(10, 19),
                    left_at=at(12, 12),
                ),
                self.membership("p4", at(10, 19)),
                self.membership(
                    "p5",
                    at(10, 19),
                    active=False,
                ),
            ],
        )

        for filename in (
            "submissions.json",
            "corrections.json",
            "membership_events.json",
            "system_events.json",
        ):
            self.write(filename, [])

        lifecycle_patch = patch(
            "src.ui.routes.participant_routes"
            ".reconcile_cycle_lifecycle",
            return_value=[],
        )

        self.mock_reconcile = lifecycle_patch.start()
        self.addCleanup(lifecycle_patch.stop)

    def write(self, filename, rows):
        save_list(str(self.data_dir / filename), rows)

    def membership(
        self,
        participant_id,
        joined_at,
        left_at=None,
        active=True,
    ):
        return {
            "cycle_id": "spring26",
            "participant_id": participant_id,
            "active_in_cycle": active,
            "joined_at": joined_at.isoformat(),
            "left_at": (
                left_at.isoformat()
                if left_at is not None
                else None
            ),
            "inactive_reason": None if active else "auto",
            "inactive_effective_score_day": (
                None if active else "2026-03-14"
            ),
        }

    def snapshot(self):
        return {
            path.name: path.read_bytes()
            for path in self.data_dir.iterdir()
            if path.is_file()
        }

    def get_page(self, path, now):
        with freeze_time(
            now,
            "datetime.datetime",
            "src.ui.routes.admin_routes.datetime",
        ):
            response = self.client.get(path)

        self.assertEqual(response.status_code, 200)

        html = response.data.decode("utf-8")

        return html, FormParser(html)

    def assert_correction_disabled(self, form):
        for element_id in (
            "participant_id",
            "new_points",
            "reason",
            "add-correction",
        ):
            self.assertIn(
                "disabled",
                form.elements[element_id],
            )

    def assert_submit_disabled(self, form):
        for element_id in ("participant_id", "points"):
            self.assertIn(
                "disabled",
                form.elements[element_id],
            )

        self.assertTrue(
            any(
                button.get("type") == "submit"
                and "disabled" in button
                for button in form.buttons
            )
        )

    def test_correction_points_match_backend_limits(self):
        _, form = self.get_page(
            "/admin/corrections?score_day=2026-03-14",
            at(16, 15),
        )

        points = form.elements["new_points"]

        self.assertEqual(points["min"], "-3")
        self.assertEqual(points["max"], "5")
        self.assertEqual(points["step"], "1")
        self.assertIn("required", points)

    def test_correction_requires_loading_a_score_day(self):
        html, form = self.get_page(
            "/admin/corrections",
            at(16, 15),
        )

        self.assertIn(
            "Select a score day and load eligible participants.",
            html,
        )

        self.assertEqual(
            form.options["participant_id"],
            [""],
        )

        self.assert_correction_disabled(form)

    def test_outside_cycle_correction_disables_form(self):
        html, form = self.get_page(
            "/admin/corrections?score_day=2026-04-01",
            at(16, 15),
        )

        self.assertIn(
            "No cycle contains the selected score day.",
            html,
        )

        self.assertEqual(
            form.options["participant_id"],
            [""],
        )

        self.assert_correction_disabled(form)

    def test_invalid_correction_date_disables_form(self):
        html, form = self.get_page(
            "/admin/corrections?score_day=not-a-date",
            at(16, 15),
        )

        self.assertIn("Score day must be a valid date.", html)
        self.assert_correction_disabled(form)

    def test_uncompleted_score_day_disables_correction(self):
        html, form = self.get_page(
            "/admin/corrections?score_day=2026-03-16",
            at(16, 15),
        )

        self.assertIn(
            "Corrections may only be applied to completed score days.",
            html,
        )

        self.assert_correction_disabled(form)

    def test_correction_choices_respect_historical_eligibility(self):
        _, form = self.get_page(
            "/admin/corrections?score_day=2026-03-14",
            at(16, 15),
        )

        self.assertEqual(
            set(form.options["participant_id"]),
            {"", "p1", "p5"},
        )

        self.assertNotIn(
            "disabled",
            form.elements["participant_id"],
        )

        self.assertIn(
            "readonly",
            form.elements["score_day"],
        )

        self.assertEqual(
            form.elements["score_day"]["value"],
            "2026-03-14",
        )

        _, historical_form = self.get_page(
            "/admin/corrections?score_day=2026-03-11",
            at(16, 15),
        )

        self.assertIn(
            "p3",
            historical_form.options["participant_id"],
        )

    def test_no_eligible_participants_disables_correction(self):
        self.write("memberships.json", [])

        html, form = self.get_page(
            "/admin/corrections?score_day=2026-03-14",
            at(16, 15),
        )

        self.assertIn(
            "No eligible participants for the selected score day.",
            html,
        )

        self.assert_correction_disabled(form)

    def test_closed_window_disables_submission_controls(self):
        for now in (at(16, 12), at(16, 19, 59)):
            with self.subTest(now=now):
                html, form = self.get_page("/submit", now)

                self.assertIn(
                    "The daily scoring window is closed.",
                    html,
                )

                self.assertIn(
                    "2026-03-16 20:00 CET",
                    html,
                )

                self.assert_submit_disabled(form)

        self.assertEqual(
            self.mock_reconcile.call_count,
            2,
        )

    def test_open_window_enables_submission_controls(self):
        for now in (at(16, 11, 59), at(16, 20)):
            with self.subTest(now=now):
                html, form = self.get_page("/submit", now)

                self.assertNotIn(
                    "The daily scoring window is closed.",
                    html,
                )

                for element_id in ("participant_id", "points"):
                    self.assertNotIn(
                        "disabled",
                        form.elements[element_id],
                    )

                self.assertTrue(
                    any(
                        button.get("type") == "submit"
                        and "disabled" not in button
                        for button in form.buttons
                    )
                )

    def test_completed_cycle_does_not_advertise_next_window(self):
        html, form = self.get_page(
            "/submit",
            at(21, 12),
        )

        self.assertIn(
            "No active cycle is currently accepting submissions.",
            html,
        )

        self.assertNotIn("Next scoring window opens", html)
        self.assert_submit_disabled(form)

    def test_closed_window_post_does_not_record_submission(self):
        before = self.snapshot()

        with freeze_time(
            at(16, 15),
            "datetime.datetime",
        ), patch(
            "src.gymchallenge.submission_service.record_submission",
        ) as mock_record:

            response = self.client.post(
                "/submit",
                data={
                    "participant_id": "p1",
                    "points": "3",
                },
            )

        self.assertEqual(response.status_code, 302)
        mock_record.assert_not_called()
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
