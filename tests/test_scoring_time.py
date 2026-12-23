import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.scoring_time import (
    is_within_checkin_window,
    score_day_for_timestamp,
    first_eligible_score_day,
    last_eligible_score_day,
    last_completed_score_day,
)


BERLIN = ZoneInfo("Europe/Berlin")


class TestScoringTime(unittest.TestCase):
    def test_window_boundaries(self):
        # 19:59 is invalid
        dt = datetime.fromisoformat("2026-03-02T19:59:00+01:00")
        self.assertFalse(is_within_checkin_window(dt, BERLIN))
        self.assertIsNone(score_day_for_timestamp(dt, BERLIN))

        # 20:00 is valid and maps to same day
        dt = datetime.fromisoformat("2026-03-02T20:00:00+01:00")
        self.assertTrue(is_within_checkin_window(dt, BERLIN))
        self.assertEqual(score_day_for_timestamp(dt, BERLIN).isoformat(), "2026-03-02")

        # 11:59 is valid and maps to previous day
        dt = datetime.fromisoformat("2026-03-03T11:59:00+01:00")
        self.assertTrue(is_within_checkin_window(dt, BERLIN))
        self.assertEqual(score_day_for_timestamp(dt, BERLIN).isoformat(), "2026-03-02")

        # 12:00 is invalid
        dt = datetime.fromisoformat("2026-03-03T12:00:00+01:00")
        self.assertFalse(is_within_checkin_window(dt, BERLIN))
        self.assertIsNone(score_day_for_timestamp(dt, BERLIN))

    def test_requires_timezone_aware(self):
        dt = datetime(2026, 3, 2, 20, 0, 0)  # naive
        with self.assertRaises(ValueError):
            is_within_checkin_window(dt, BERLIN)

    def test_time_zone_conversion(self):
        # This timestamp is 19:00 UTC which is 20:00 Berlin (CET) on this date.
        dt = datetime.fromisoformat("2026-03-02T19:00:00+00:00")
        self.assertTrue(is_within_checkin_window(dt, BERLIN))
        self.assertEqual(score_day_for_timestamp(dt, BERLIN).isoformat(), "2026-03-02")

    def test_first_eligible_score_day_boundaries(self):
        # Midnight maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T00:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 09:00 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T09:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 11:59 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T11:59:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 12:00 maps to the next score day
        dt = datetime.fromisoformat("2026-03-05T12:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

        # 15:00 maps to the next score day
        dt = datetime.fromisoformat("2026-03-05T15:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

        # 19:59 maps to the next score day
        dt = datetime.fromisoformat("2026-03-05T19:59:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

        # 20:00 maps to the current score day
        dt = datetime.fromisoformat("2026-03-05T20:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

        # 21:00 maps to the current score day
        dt = datetime.fromisoformat("2026-03-05T21:00:00+01:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

    def test_first_eligible_score_day_timezone_conversion(self):
        # 11:30 UTC is 12:30 Berlin, after the previous window closes.
        dt = datetime.fromisoformat("2026-03-05T11:30:00+00:00")
        self.assertEqual(
            first_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

    def test_first_eligible_score_day_requires_timezone_aware(self):
        dt = datetime(2026, 3, 2, 20, 0, 0)  # naive
        with self.assertRaises(ValueError):
            first_eligible_score_day(dt, BERLIN)

    def test_last_eligible_score_day_boundaries(self):
        # Midnight maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T00:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 09:00 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T09:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 11:59 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T11:59:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 12:00 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T12:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 15:00 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T15:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 19:59 maps to the previous score day
        dt = datetime.fromisoformat("2026-03-05T19:59:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-04",
        )

        # 20:00 maps to the current score day
        dt = datetime.fromisoformat("2026-03-05T20:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

        # 21:00 maps to the current score day
        dt = datetime.fromisoformat("2026-03-05T21:00:00+01:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

    def test_last_eligible_score_day_timezone_conversion(self):
        # 19:30 UTC is 20:30 Berlin, after the next scoring window opens.
        dt = datetime.fromisoformat("2026-03-05T19:30:00+00:00")
        self.assertEqual(
            last_eligible_score_day(dt, BERLIN).isoformat(),
            "2026-03-05",
        )

    def test_last_eligible_score_day_requires_timezone_aware(self):
        dt = datetime(2026, 3, 2, 20, 0, 0)  # naive
        with self.assertRaises(ValueError):
            last_eligible_score_day(dt, BERLIN)

    def test_last_completed_score_day_boundaries(self):
        dt = datetime.fromisoformat("2026-03-16T00:00:00+01:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-14",
        )

        dt = datetime.fromisoformat("2026-03-16T11:59:00+01:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-14",
        )

        dt = datetime.fromisoformat("2026-03-16T12:00:00+01:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-15",
        )

        dt = datetime.fromisoformat("2026-03-16T19:59:00+01:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-15",
        )

        dt = datetime.fromisoformat("2026-03-16T20:00:00+01:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-15",
        )

    def test_last_completed_score_day_timezone_conversion(self):
        dt = datetime.fromisoformat("2026-03-16T10:59:00+00:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-14",
        )

        dt = datetime.fromisoformat("2026-03-16T11:00:00+00:00")
        self.assertEqual(
            last_completed_score_day(dt, BERLIN).isoformat(),
            "2026-03-15",
        )

    def test_last_completed_score_day_requires_timezone_aware(self):
        dt = datetime(2026, 3, 2, 20, 0, 0)  # naive
        with self.assertRaises(ValueError):
            last_completed_score_day(dt, BERLIN)

if __name__ == "__main__":
    unittest.main()
