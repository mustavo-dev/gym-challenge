import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo
from src.gymchallenge.models import Submission
from src.gymchallenge.submission_ops import has_duplicate_submission, validate_submission_points

BERLIN = ZoneInfo("Europe/Berlin")

class SubmissionOpsTests(unittest.TestCase):
    def test_detects_duplicate_submission(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertTrue(result)

    def test_different_cycle_is_not_duplicate(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c2",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertFalse(result)

    def test_different_participant_is_not_duplicate(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p2",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertFalse(result)

    def test_different_score_day_is_not_duplicate(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        score_day = date(2026, 3, 6)

        result = has_duplicate_submission(
            submissions=[existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertFalse(result)

    def test_empty_submission_has_no_duplicate(self):
        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertFalse(result)

    def test_detects_duplicate_after_midnight(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertTrue(result)

    def test_detects_duplicate_among_multiple_submissions(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        unrelated_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p2",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        score_day = date(2026, 3, 7)

        result = has_duplicate_submission(
            submissions=[unrelated_submission, existing_submission],
            cycle_id="c1",
            participant_id="p1",
            score_day=score_day,
            tz=BERLIN,
        )

        self.assertTrue(result)

    def test_rejects_points_below_minimum(self):
        with self.assertRaisesRegex(ValueError, "between -3 and 5"):
            validate_submission_points(points=-4)

    def test_rejects_points_above_maximum(self):
        with self.assertRaisesRegex(ValueError, "between -3 and 5"):
            validate_submission_points(points=6)

    def test_accepts_minimum_points(self):
        validate_submission_points(points=-3)

    def test_accepts_maximum_points(self):
        validate_submission_points(points=5)
