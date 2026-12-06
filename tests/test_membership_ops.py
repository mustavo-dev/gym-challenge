import unittest
from datetime import date, datetime, tzinfo
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Membership
from src.gymchallenge.membership_ops import(
    has_membership,
    is_membership_eligible_at,
)

BERLIN = ZoneInfo("Europe/Berlin")
UTC = ZoneInfo("UTC")

class UndefinedOffsetTimezone(tzinfo):
    def utcoffset(self, dt):
        return None

class TestMembershipOps(unittest.TestCase):
    def test_has_membership(self):
        rows = [
            {"cycle_id": "c1", "participant_id": "p1"},
            {"cycle_id": "c2", "participant_id": "p1"},
        ]
        self.assertTrue(has_membership(rows, "c1", "p1"))
        self.assertFalse(has_membership(rows, "c1", "p2"))

    def test_membership_eligibility_respects_timestamp_boundaries(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-05T21:00:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        cases = [
            (datetime(2026, 3, 1, 19, 59, tzinfo=BERLIN), False),
            (datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN), True),
            (datetime(2026, 3, 3, 15, 00, tzinfo=BERLIN), True),
            (datetime(2026, 3, 5, 20, 59, tzinfo=BERLIN), True),
            (datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN), False),
            (datetime(2026, 3, 5, 21, 1, tzinfo=BERLIN), False),
        ]

        for timestamp, expected in cases:
            with self.subTest(timestamp=timestamp):
                actual = is_membership_eligible_at(
                    membership=membership,
                    timestamp=timestamp,
                )

                self.assertEqual(actual, expected)

    def test_membership_eligibility_without_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        actual = is_membership_eligible_at(
            membership=membership,
            timestamp=datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN),
        )

        self.assertTrue(actual)

    def test_inactive_membership_remains_eligible(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason="Four Consecutive missed days",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        actual = is_membership_eligible_at(
            membership=membership,
            timestamp=datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN),
        )

        self.assertTrue(actual)

    def test_membership_eligibility_across_timezones(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-05T21:00:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        cases = [
            (datetime(2026, 3, 1, 18, 59, tzinfo=UTC), False),
            (datetime(2026, 3, 1, 19, 00, tzinfo=UTC), True),
            (datetime(2026, 3, 5, 19, 59, tzinfo=UTC), True),
            (datetime(2026, 3, 5, 20, 00, tzinfo=UTC), False),
        ]

        for timestamp, expected in cases:
            with self.subTest(timestamp=timestamp):
                actual = is_membership_eligible_at(
                    membership=membership,
                    timestamp=timestamp,
                )

                self.assertEqual(actual, expected)

    def test_membership_eligibility_during_dst_fallback(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 10, 25, 2, 30, tzinfo=BERLIN, fold=0),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        actual = is_membership_eligible_at(
            membership=membership,
            timestamp=datetime(2026, 10, 25, 2, 15, tzinfo=BERLIN, fold=1),
        )

        self.assertTrue(actual)

    def test_departure_eligibility_during_dst_fallback(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 10, 24, 20, 00, tzinfo=BERLIN, fold=0),
            left_at=datetime(2026, 10, 25, 2, 30, tzinfo=BERLIN, fold=0),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        actual = is_membership_eligible_at(
            membership=membership,
            timestamp=datetime(2026, 10, 25, 2, 15, tzinfo=BERLIN, fold=1),
        )

        self.assertFalse(actual)

    def test_membership_eligibility_rejects_naive_timestamp(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        with self.assertRaises(ValueError):
            is_membership_eligible_at(
                membership=membership,
                timestamp=datetime(2026, 3, 5, 21, 00),
            )

    def test_membership_eligibility_rejects_naive_joined_at(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        with self.assertRaises(ValueError):
            is_membership_eligible_at(
                membership=membership,
                timestamp=datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN),
            )

    def test_membership_eligibility_rejects_naive_left_at(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 5, 21, 00),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        with self.assertRaises(ValueError):
            is_membership_eligible_at(
                membership=membership,
                timestamp=datetime(2026, 3, 5, 20, 30, tzinfo=BERLIN),
            )

        with self.assertRaises(ValueError):
            is_membership_eligible_at(
                membership=membership,
                timestamp=datetime(2026, 3, 1, 19, 59, tzinfo=BERLIN)
            )

    def test_membership_eligibility_rejects_undefined_utc_offset(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        with self.assertRaises(ValueError):
            is_membership_eligible_at(
                membership=membership,
                timestamp=datetime(2026, 3, 5, 21, 00, tzinfo=UndefinedOffsetTimezone())
            )

if __name__ == "__main__":
    unittest.main()
