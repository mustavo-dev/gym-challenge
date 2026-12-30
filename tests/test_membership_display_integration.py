import re
import unittest

from datetime import date, datetime, timedelta
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.gymchallenge.storage_json import load_list, save_list
from src.ui.app import create_app
from tests.helpers import freeze_time


BERLIN = ZoneInfo("Europe/Berlin")
CYCLE_ID = "summer26"

START_DAY = date(2026, 6, 22)
END_DAY = date(2026, 6, 28)

PARTICIPANTS = {
    "p1": "Member, One",
    "p2": "Member, Two",
    "p3": "Member, Three",
    "p4": "Member, Four",
    "p5": "Member, Five",
}


def at(day, hour=13, minute=0):
    return datetime(
        2026, 6, day, hour, minute, tzinfo=BERLIN
    )


class TestMembershipDisplayIntegration(unittest.TestCase):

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

        self.app = create_app(
            instance_path=str(instance_dir),
            test_config={
                "GYM_TIMEZONE": "Europe/Berlin",
                "TESTING": True,
            },
        )

        self.app.config.update(
            TESTING=True,
            SECRET_KEY="membership-integration-test",
            GYM_TIMEZONE="Europe/Berlin",
            ADMIN_NAME="Test Admin",
        )

        self.client = self.app.test_client()

        self.create_dataset()

    def write_rows(self, filename, rows):
        save_list(
            str(self.data_dir / filename),
            rows,
        )

    def read_rows(self, filename):
        return load_list(
            str(self.data_dir / filename)
        )

    def create_dataset(self):
        participants = []
        memberships = []
        submissions = []

        joined_at = at(21).isoformat()

        for participant_id, display_name in PARTICIPANTS.items():
            last_name, first_name = display_name.split(", ")

            participants.append({
                "participant_id": participant_id,
                "first_name": first_name,
                "last_name": last_name,
                "created_at": joined_at,
                "archived": False,
            })

            memberships.append({
                "cycle_id": CYCLE_ID,
                "participant_id": participant_id,
                "active_in_cycle": True,
                "joined_at": joined_at,
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            })

        # P1–P4 participate on the first four score days.
        # P5 misses all four.
        for offset in range(4):
            score_day = START_DAY + timedelta(days=offset)

            for participant_id in ("p1", "p2", "p3", "p4"):
                submitted_at = datetime(
                    score_day.year,
                    score_day.month,
                    score_day.day,
                    21,
                    0,
                    tzinfo=BERLIN,
                )

                submissions.append({
                    "submission_id": (
                        f"sub-{participant_id}-{offset}"
                    ),
                    "cycle_id": CYCLE_ID,
                    "participant_id": participant_id,
                    "submitted_at": submitted_at.isoformat(),
                    "points": 3,
                    "source": "ui",
                })

        self.write_rows("participants.json", participants)
        self.write_rows("memberships.json", memberships)
        self.write_rows("submissions.json", submissions)

        self.write_rows("cycles.json", [{
            "cycle_id": CYCLE_ID,
            "name": "Summer 2026",
            "start_day": START_DAY.isoformat(),
            "end_day": END_DAY.isoformat(),
            "created_at": joined_at,
        }])

        self.write_rows("corrections.json", [])
        self.write_rows("membership_events.json", [])
        self.write_rows("system_events.json", [])

    def get_membership_page(self, as_of):
        with freeze_time(
            as_of,
            "src.ui.routes.admin_routes.datetime",
            "src.ui.services.membership_ui_service.datetime",
        ):
            response = self.client.get("/admin/memberships")

        self.assertEqual(response.status_code, 200)

        return response.get_data(as_text=True)

    def displayed_statuses(self, html):
        matches = re.findall(
            r"<li>\s*"
            r"<strong>(.*?)</strong><br>\s*"
            r"Cycle:\s*(.*?)<br>\s*"
            r"Status:\s*(.*?)<br>",
            html,
            flags=re.DOTALL,
        )

        statuses = {}

        for name, cycle_id, status in matches:
            name = unescape(name.strip())

            self.assertEqual(cycle_id.strip(), CYCLE_ID)
            self.assertNotIn(name, statuses)

            statuses[name] = status.strip()

        self.assertEqual(len(statuses), len(PARTICIPANTS))

        return statuses

    def stored_membership(self, participant_id):
        return next(
            row
            for row in self.read_rows("memberships.json")
            if row["participant_id"] == participant_id
        )

    def expected_statuses(self, inactive_ids=()):
        return {
            display_name: (
                "Inactive"
                if participant_id in inactive_ids
                else "Active"
            )
            for participant_id, display_name in PARTICIPANTS.items()
        }

    def test_all_members_display_active_before_inactivity(self):
        html = self.get_membership_page(at(23))

        self.assertEqual(
            self.displayed_statuses(html),
            self.expected_statuses(),
        )

        self.assertEqual(
            self.read_rows("membership_events.json"),
            [],
        )

    def test_four_missed_days_display_correct_inactive_member(self):
        html = self.get_membership_page(at(26))

        self.assertEqual(
            self.displayed_statuses(html),
            self.expected_statuses(inactive_ids=("p5",)),
        )

        membership = self.stored_membership("p5")

        self.assertFalse(membership["active_in_cycle"])

        self.assertEqual(
            membership["inactive_effective_score_day"],
            "2026-06-26",
        )

        events = self.read_rows("membership_events.json")

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["participant_id"], "p5")
        self.assertEqual(events[0]["event_type"], "auto_inactive")
        self.assertEqual(
            events[0]["effective_score_day"],
            "2026-06-26",
        )

        # Repeated access must preserve both display and history.
        repeated_html = self.get_membership_page(at(26))

        self.assertEqual(
            self.displayed_statuses(repeated_html),
            self.expected_statuses(inactive_ids=("p5",)),
        )

        self.assertEqual(
            self.read_rows("membership_events.json"),
            events,
        )

    def test_reactivated_membership_displays_active(self):
        self.get_membership_page(at(26))

        self.assertFalse(
            self.stored_membership("p5")["active_in_cycle"]
        )

        # Represent a genuine submission recorded after inactivity.
        submissions = self.read_rows("submissions.json")

        submissions.append({
            "submission_id": "sub-p5-reactivation",
            "cycle_id": CYCLE_ID,
            "participant_id": "p5",
            "submitted_at": at(26, 21).isoformat(),
            "points": 4,
            "source": "ui",
        })

        self.write_rows("submissions.json", submissions)

        html = self.get_membership_page(at(27))

        self.assertEqual(
            self.displayed_statuses(html),
            self.expected_statuses(),
        )

        membership = self.stored_membership("p5")

        self.assertTrue(membership["active_in_cycle"])

        self.assertIsNone(
            membership["inactive_effective_score_day"]
        )

        events = self.read_rows("membership_events.json")

        self.assertEqual(len(events), 2)

        self.assertEqual(
            [event["event_type"] for event in events],
            [
                "auto_inactive",
                "auto_reactivate_submission",
            ],
        )

        self.assertTrue(
            all(
                event["participant_id"] == "p5"
                for event in events
            )
        )

    def test_v12_acceptance_trial_membership_status_replay(self):
        historical_names = {
            "p1": "Suller, Adam",
            "p2": "Vram, Vick",
            "p3": "Longwood, Andrew",
            "p4": "Thomas, Dick",
            "p5": "Weatherwood, Frank",
        }

        historical_scores = {
            "p1": [4, 5, 5, 3, 5, 4, 5],
            "p2": [2, 3, 1, 4, 3, 2, 4],
            "p3": [2, 1, 3, 4, 5, 5, 5],
            "p4": [1, 0, 0, 1, 0, 1, 0],
            "p5": [None, None, None, None, None, 4, None],
        }

        participants = self.read_rows("participants.json")

        for row in participants:
            last_name, first_name = historical_names[
                row["participant_id"]
            ].split(", ")

            row["first_name"] = first_name
            row["last_name"] = last_name

        self.write_rows("participants.json", participants)

        submissions = []

        for participant_id, scores in historical_scores.items():
            for offset, points in enumerate(scores):
                if points is None:
                    continue

                score_day = START_DAY + timedelta(days=offset)

                submitted_at = datetime(
                    score_day.year,
                    score_day.month,
                    score_day.day,
                    21,
                    0,
                    tzinfo=BERLIN,
                )

                # The historical Day 5 submissions were
                # entered the following morning.
                if offset == 4:
                    submitted_at = at(27, 8, 30)

                submissions.append({
                    "submission_id": (
                        f"historical-{participant_id}-{offset}"
                    ),
                    "cycle_id": CYCLE_ID,
                    "participant_id": participant_id,
                    "submitted_at": submitted_at.isoformat(),
                    "points": points,
                    "source": "ui",
                })

        checkpoints = [
            (at(23), ()),
            (at(25), ()),
            (at(26), ("p5",)),
            (at(27, 8, 29), ("p5",)),
            (at(27, 9), ("p5",)),
            (at(28), ()),
            (
                datetime(
                    2026, 6, 29, 13, 0, tzinfo=BERLIN
                ),
                (),
            ),
        ]

        for as_of, inactive_ids in checkpoints:
            with self.subTest(as_of=as_of):
                available_submissions = [
                    row
                    for row in submissions
                    if datetime.fromisoformat(
                        row["submitted_at"]
                    ) <= as_of
                ]

                self.write_rows(
                    "submissions.json",
                    available_submissions,
                )

                expected = {
                    display_name: (
                        "Inactive"
                        if participant_id in inactive_ids
                        else "Active"
                    )
                    for participant_id, display_name
                    in historical_names.items()
                }

                html = self.get_membership_page(as_of)

                self.assertEqual(
                    self.displayed_statuses(html),
                    expected,
                )

        events = self.read_rows("membership_events.json")

        self.assertEqual(
            [
                (
                    event["participant_id"],
                    event["event_type"],
                    event["effective_score_day"],
                )
                for event in events
            ],
            [
                ("p5", "auto_inactive", "2026-06-26"),
                (
                    "p5",
                    "auto_reactivate_submission",
                    "2026-06-27",
                ),
            ],
        )

if __name__ == "__main__":
    unittest.main()
