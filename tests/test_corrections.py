import unittest

from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Submission, Correction
from src.gymchallenge.scoring_engine import compute_daily_scores


BERLIN = ZoneInfo("Europe/Berlin")
SCORE_DAY = date(2026, 3, 1)


class TestCorrections(unittest.TestCase):

    def correction(
        self,
        correction_id="c1",
        points=2,
        created_at=None,
        participant_id="p1",
        score_day=SCORE_DAY,
    ):
        if created_at is None:
            created_at = datetime(
                2026, 3, 2, 13, 0, tzinfo=BERLIN
            )

        return Correction(
            correction_id=correction_id,
            cycle_id="cy1",
            participant_id=participant_id,
            score_day=score_day,
            new_points=points,
            reason="Administrative correction",
            created_at=created_at,
            admin="Test Admin",
        )

    def compute(self, corrections, **overrides):
        arguments = {
            "participant_ids": ["p1"],
            "submissions": [],
            "tz": BERLIN,
            "cycle_start": SCORE_DAY,
            "cycle_end": SCORE_DAY,
            "missing_points": -3,
            "corrections": corrections,
        }

        arguments.update(overrides)

        return compute_daily_scores(**arguments)

    def test_correction_overrides_points_only(self):
        result = self.compute([self.correction()])

        self.assertEqual(result["p1"][SCORE_DAY].points, 2)
        self.assertFalse(result["p1"][SCORE_DAY].participated)

    def test_correction_preserves_valid_participation(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="cy1",
            participant_id="p1",
            submitted_at=datetime(
                2026, 3, 1, 21, 0, tzinfo=BERLIN
            ),
            points=5,
            source="ui",
        )

        result = self.compute(
            [self.correction(points=-3)],
            submissions=[submission],
        )

        self.assertEqual(result["p1"][SCORE_DAY].points, -3)
        self.assertTrue(result["p1"][SCORE_DAY].participated)

    def test_latest_correction_wins(self):
        earlier = self.correction(
            correction_id="c1",
            points=1,
            created_at=datetime(
                2026, 3, 2, 13, 0, tzinfo=BERLIN
            ),
        )

        later = self.correction(
            correction_id="c2",
            points=3,
            created_at=datetime(
                2026, 3, 2, 14, 0, tzinfo=BERLIN
            ),
        )

        for corrections in ([earlier, later], [later, earlier]):
            with self.subTest(corrections=corrections):
                result = self.compute(corrections)

                self.assertEqual(
                    result["p1"][SCORE_DAY].points,
                    3,
                )

    def test_identical_timestamps_use_append_order(self):
        first = self.correction(
            correction_id="c1",
            points=1,
        )

        second = self.correction(
            correction_id="c2",
            points=5,
        )

        a = self.compute([first, second])
        b = self.compute([second, first])

        self.assertEqual(a["p1"][SCORE_DAY].points, 5)
        self.assertEqual(b["p1"][SCORE_DAY].points, 1)

    def test_correction_isolates_participant_and_score_day(self):
        second_day = date(2026, 3, 2)

        result = self.compute(
            [self.correction(points=4)],
            participant_ids=["p1", "p2"],
            cycle_end=second_day,
        )

        self.assertEqual(result["p1"][SCORE_DAY].points, 4)
        self.assertEqual(result["p1"][second_day].points, -3)
        self.assertEqual(result["p2"][SCORE_DAY].points, -3)
        self.assertEqual(result["p2"][second_day].points, -3)

    def test_precedence_uses_actual_instant_across_dst_fold(self):
        score_day = date(2026, 10, 23)

        earlier = self.correction(
            correction_id="c1",
            score_day=score_day,
            points=1,
            created_at=datetime(
                2026, 10, 25, 2, 45,
                tzinfo=BERLIN,
                fold=0,
            ),
        )

        later = self.correction(
            correction_id="c2",
            score_day=score_day,
            points=5,
            created_at=datetime(
                2026, 10, 25, 2, 15,
                tzinfo=BERLIN,
                fold=1,
            ),
        )

        result = self.compute(
            [earlier, later],
            cycle_start=score_day,
            cycle_end=score_day,
        )

        self.assertEqual(result["p1"][score_day].points, 5)

    def test_rejects_timezone_naive_correction_timestamp(self):
        correction = self.correction(
            created_at=datetime(2026, 3, 2, 13, 0),
        )

        with self.assertRaisesRegex(ValueError, "timezone-aware"):
            self.compute([correction])


if __name__ == "__main__":
    unittest.main()
