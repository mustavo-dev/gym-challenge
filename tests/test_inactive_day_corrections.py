import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Correction, Cycle, Membership
from src.gymchallenge.report_service import build_cycle_report
from src.gymchallenge.scoring_engine import (
    build_leaderboard,
    compute_daily_scores,
)


BERLIN = ZoneInfo("Europe/Berlin")


def day(number: int) -> date:
    return date(2027, 1, number)


def at(number: int, hour: int = 13) -> datetime:
    return datetime(
        2027, 1, number, hour, 0, tzinfo=BERLIN
    )


class TestInactiveDayCorrections(unittest.TestCase):
    def setUp(self):
        self.cycle = Cycle(
            cycle_id="winter27",
            name="Winter 2027",
            start_day=day(4),
            end_day=day(17),
            created_at=at(3),
        )

        self.membership = Membership(
            cycle_id="winter27",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=at(3),
        )

        self.participant_rows = [
            {
                "participant_id": "p1",
                "first_name": "Luke",
                "last_name": "Walker",
                "archived": False,
            }
        ]

    def correction(
        self,
        score_day: int,
        points: int,
        correction_id: str = "corr1",
        created_day: int = 10,
        created_hour: int = 13,
    ) -> Correction:
        return Correction(
            correction_id=correction_id,
            cycle_id="winter27",
            participant_id="p1",
            score_day=day(score_day),
            new_points=points,
            reason="Administrative score correction",
            created_at=at(created_day, created_hour),
            admin="Admin",
        )

    def report(
        self,
        corrections=None,
        include_inactive=True,
        as_of=None,
    ):
        return build_cycle_report(
            cycle_id="winter27",
            cycles=[self.cycle],
            memberships=[self.membership],
            membership_events=[],
            submissions=[],
            corrections=corrections or [],
            participant_rows=self.participant_rows,
            as_of=as_of or at(10, 14),
            tz=BERLIN,
            include_inactive=include_inactive,
            system_events=[],
        )

    def test_uncorrected_inactive_days_contribute_zero(self):
        result = self.report()

        self.assertEqual(
            result.leaderboard,
            [("p1", -12)],
        )

    def test_positive_correction_counts_on_inactive_day(self):
        result = self.report(
            corrections=[self.correction(8, 5)]
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", -7)],
        )

    def test_negative_correction_counts_on_inactive_day(self):
        result = self.report(
            corrections=[self.correction(8, -3)]
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", -15)],
        )

    def test_zero_correction_counts_without_penalty(self):
        result = self.report(
            corrections=[self.correction(8, 0)]
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", -12)],
        )

    def test_multiple_corrected_inactive_days_count(self):
        result = self.report(
            corrections=[
                self.correction(8, 5),
                self.correction(9, 2, correction_id="corr2"),
            ]
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", -5)],
        )

    def test_correction_does_not_reactivate_membership(self):
        result = self.report(
            corrections=[self.correction(8, 5)],
            include_inactive=False,
        )

        self.assertEqual(result.leaderboard, [])

    def test_corrections_do_not_reset_missed_day_streak(self):
        corrections = [
            self.correction(6, 0),
            self.correction(8, 5, correction_id="corr2"),
        ]

        included = self.report(
            corrections=corrections,
            include_inactive=True,
        )

        excluded = self.report(
            corrections=corrections,
            include_inactive=False,
        )

        self.assertEqual(
            included.leaderboard,
            [("p1", -4)],
        )
        self.assertEqual(excluded.leaderboard, [])

    def test_latest_correction_wins_on_inactive_day(self):
        result = self.report(
            corrections=[
                self.correction(8, 5),
                self.correction(
                    8,
                    -3,
                    correction_id="corr2",
                    created_hour=14,
                ),
            ],
            as_of=at(10, 15),
        )

        self.assertEqual(
            result.leaderboard,
            [("p1", -15)],
        )

    def test_future_correction_is_not_counted(self):
        corrections = [
            self.correction(
                8,
                5,
                created_day=11,
            )
        ]

        before = self.report(
            corrections=corrections,
            as_of=at(10, 14),
        )

        after = self.report(
            corrections=corrections,
            as_of=at(11, 14),
        )

        self.assertEqual(
            before.leaderboard,
            [("p1", -12)],
        )
        self.assertEqual(
            after.leaderboard,
            [("p1", -7)],
        )

    def test_daily_correction_does_not_establish_participation(self):
        daily = compute_daily_scores(
            participant_ids=["p1"],
            submissions=[],
            tz=BERLIN,
            cycle_start=day(4),
            cycle_end=day(10),
            missing_points=-3,
            corrections=[self.correction(8, 5)],
        )

        self.assertEqual(
            daily["p1"][day(8)].points,
            5,
        )

        self.assertFalse(
            daily["p1"][day(8)].participated
        )

    def test_corrections_outside_membership_are_excluded(self):
        membership = Membership(
            cycle_id="winter27",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=at(5, 20),
            left_at=at(11, 12),
            inactive_reason="auto",
            inactive_effective_score_day=day(9),
        )

        daily = compute_daily_scores(
            participant_ids=["p1"],
            submissions=[],
            tz=BERLIN,
            cycle_start=day(4),
            cycle_end=day(12),
            missing_points=-3,
            corrections=[
                self.correction(
                    4, 5, "before-join", created_day=13
                ),
                self.correction(
                    9, 2, "eligible-inactive", created_day=13
                ),
                self.correction(
                    11, 5, "after-departure", created_day=13
                ),
            ],
        )

        result = build_leaderboard(
            memberships=[membership],
            membership_events=[],
            daily=daily,
            from_day=day(4),
            to_day=day(12),
            tz=BERLIN,
            include_inactive=True,
        )

        # January 5–8: four active missed days = -12.
        # January 9: corrected inactive day = +2.
        # January 10: uncorrected inactive day = 0.
        # January 4 and January 11–12: ineligible.

        self.assertEqual(result, [("p1", -10)])


if __name__ == "__main__":
    unittest.main()
