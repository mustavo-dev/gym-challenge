"""Regression tests for chronological administrative display ordering."""

import unittest

from datetime import datetime, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.ui.services.correction_ui_service import (
    get_corrections_for_list,
)
from src.ui.services.history_ui_service import (
    filter_and_sort_history_for_view,
    get_history_for_list,
)
from src.ui.services.submission_ui_service import (
    filter_and_sort_submissions_for_view,
    get_submissions_for_list,
)
from src.ui.services.timestamp_sort import timestamp_sort_key


BERLIN = ZoneInfo("Europe/Berlin")


# These three timestamps are in chronological order despite
# the autumn daylight saving time transition.
EARLIEST = "2026-10-25T02:45:00+02:00"
SECOND = "2026-10-25T02:15:05+01:00"
LATEST = "2026-10-25T02:15:45+01:00"


def submission_row(submission_id, participant_id, timestamp, points):
    return {
        "submission_id": submission_id,
        "cycle_id": "fall26",
        "participant_id": participant_id,
        "submitted_at": timestamp,
        "points": points,
        "source": "ui",
    }


def correction_row(correction_id, timestamp, points):
    return {
        "correction_id": correction_id,
        "cycle_id": "fall26",
        "participant_id": "p1",
        "score_day": "2026-10-24",
        "new_points": points,
        "reason": correction_id,
        "created_at": timestamp,
        "admin": "Verification Admin",
    }


class TestAdminChronologicalViews(unittest.TestCase):

    def setUp(self):
        self.rows = {
            "participants.json": [
                {
                    "participant_id": "p1",
                    "first_name": "Luke",
                    "last_name": "Walker",
                },
                {
                    "participant_id": "p2",
                    "first_name": "Jane",
                    "last_name": "Smith",
                },
            ],
            "submissions.json": [
                submission_row("s1", "p1", EARLIEST, 3),
                submission_row("s2", "p2", SECOND, 5),
                submission_row("s3", "p1", LATEST, 3),
            ],
            "corrections.json": [
                correction_row("c1", EARLIEST, 1),
                correction_row("c2", LATEST, 5),
            ],
            "system_events.json": [
                {
                    "event_id": "e1",
                    "event_type": "participant_archived",
                    "participant_id": "p2",
                    "reason": "Verification archive",
                    "created_at": SECOND,
                    "actor": "Verification Admin",
                }
            ],
        }

    def load_view(self, module_name, function):
        with patch(
            f"{module_name}.data_path",
            side_effect=lambda name: name,
        ), patch(
            f"{module_name}.load_list",
            side_effect=lambda path: self.rows[path],
        ):
            return function()

    def submissions(self):
        with patch(
            "src.ui.services.submission_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ):
            return self.load_view(
                "src.ui.services.submission_ui_service",
                get_submissions_for_list,
            )

    def history(self):
        return self.load_view(
            "src.ui.services.history_ui_service",
            get_history_for_list,
        )

    def corrections(self):
        return self.load_view(
            "src.ui.services.correction_ui_service",
            get_corrections_for_list,
        )

    def test_timestamp_sort_key_normalizes_equivalent_instants(self):
        self.assertEqual(
            timestamp_sort_key(LATEST),
            datetime(
                2026, 10, 25, 1, 15, 45,
                tzinfo=timezone.utc,
            ),
        )

        self.assertEqual(
            timestamp_sort_key(LATEST),
            timestamp_sort_key(
                "2026-10-25T01:15:45+00:00"
            ),
        )

    def test_timestamp_sort_key_rejects_naive_timestamps(self):
        with self.assertRaisesRegex(
            ValueError,
            "timezone-aware",
        ):
            timestamp_sort_key(
                "2026-10-25T02:15:45"
            )

    def test_submission_list_uses_full_chronological_precision(self):
        rows = self.submissions()

        self.assertEqual(
            [row["submission_id"] for row in rows],
            ["s3", "s2", "s1"],
        )

    def test_submission_newest_and_oldest_sorting(self):
        rows = self.submissions()

        for sort_value, expected in (
            ("newest", ["s3", "s2", "s1"]),
            ("oldest", ["s1", "s2", "s3"]),
        ):
            with self.subTest(sort_value=sort_value):
                result = filter_and_sort_submissions_for_view(
                    submissions=list(reversed(rows)),
                    participant_id="",
                    points_value="",
                    sort_value=sort_value,
                )

                self.assertEqual(
                    [row["submission_id"] for row in result],
                    expected,
                )

    def test_submission_filters_preserve_chronological_order(self):
        rows = filter_and_sort_submissions_for_view(
            submissions=self.submissions(),
            participant_id="p1",
            points_value="3",
            sort_value="newest",
        )

        self.assertEqual(
            [row["submission_id"] for row in rows],
            ["s3", "s1"],
        )

    def test_submission_nonchronological_sorting_remains_available(self):
        rows = self.submissions()

        for sort_value, expected in (
            ("highest_points", ["s2", "s3", "s1"]),
            ("lowest_points", ["s3", "s1", "s2"]),
            ("name_az", ["s2", "s3", "s1"]),
        ):
            with self.subTest(sort_value=sort_value):
                result = filter_and_sort_submissions_for_view(
                    submissions=rows,
                    participant_id="",
                    points_value="",
                    sort_value=sort_value,
                )

                self.assertEqual(
                    [row["submission_id"] for row in result],
                    expected,
                )

    def test_history_combines_events_in_chronological_order(self):
        rows = self.history()

        self.assertEqual(
            [row["date_raw"] for row in rows],
            [LATEST, SECOND, EARLIEST],
        )

    def test_history_newest_and_oldest_sorting(self):
        rows = self.history()

        for sort_value, expected in (
            ("newest", [LATEST, SECOND, EARLIEST]),
            ("oldest", [EARLIEST, SECOND, LATEST]),
        ):
            with self.subTest(sort_value=sort_value):
                result = filter_and_sort_history_for_view(
                    history_entries=list(reversed(rows)),
                    entry_type="all",
                    participant_id="",
                    sort_value=sort_value,
                )

                self.assertEqual(
                    [row["date_raw"] for row in result],
                    expected,
                )

    def test_history_filters_preserve_chronological_order(self):
        rows = filter_and_sort_history_for_view(
            history_entries=self.history(),
            entry_type="correction",
            participant_id="p1",
            sort_value="oldest",
        )

        self.assertEqual(
            [row["date_raw"] for row in rows],
            [EARLIEST, LATEST],
        )

        self.assertTrue(
            all(
                row["entry_type_key"] == "correction"
                for row in rows
            )
        )

    def test_correction_list_uses_full_chronological_precision(self):
        self.rows["corrections.json"] = [
            correction_row("c1", EARLIEST, 1),
            correction_row("c2", SECOND, 3),
            correction_row("c3", LATEST, 5),
        ]

        rows = self.corrections()

        self.assertEqual(
            [row["correction_id"] for row in rows],
            ["c3", "c2", "c1"],
        )

    def test_correction_list_respects_append_order_for_identical_instants(self):
        self.rows["corrections.json"] = [
            correction_row("c1", LATEST, 3),
            correction_row(
                "c2",
                "2026-10-25T01:15:45+00:00",
                5,
            ),
        ]

        rows = self.corrections()

        self.assertEqual(
            [row["correction_id"] for row in rows],
            ["c2", "c1"],
        )

    def test_history_respects_identical_correction_timestamp_precedence(self):
        self.rows["corrections.json"] = [
            correction_row("c1", LATEST, 3),
            correction_row(
                "c2",
                "2026-10-25T01:15:45+00:00",
                5,
            ),
        ]

        self.rows["system_events.json"] = []

        rows = self.history()

        self.assertEqual(
            [row["event_label"] for row in rows],
            [
                "Correction to 5 points",
                "Correction to 3 points",
            ],
        )


if __name__ == "__main__":
    unittest.main()
