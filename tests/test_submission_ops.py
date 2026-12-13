import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo
from src.gymchallenge.models import Cycle, Membership, Submission
from src.gymchallenge.submission_ops import has_duplicate_submission, validate_submission_points, validate_submission, SubmissionValidationError

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
    active=True,
)

TEST_MEMBERSHIP = Membership(
    cycle_id="c1",
    participant_id="p1",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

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

    def test_validate_submission_accepts_valid_submission(self):
        result = validate_submission(
            cycle_id="c1",
            participant_id="p1",
            points=3,
            submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            memberships=[TEST_MEMBERSHIP],
            cycles=[TEST_CYCLE],
            submissions=[],
            tz=BERLIN,
        )

        self.assertEqual(result, date(2026, 3, 7))

    def test_validate_submission_rejects_invalid_points(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "between -3 and 5"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=6,
                submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "invalid_points")

    def test_validate_submission_rejects_non_member(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "not a member of the specified cycle"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p2",
                points=3,
                submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "membership_not_found")

    def test_validate_submission_rejects_closed_window(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "outside the scoring window"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "outside_scoring_window")

    def test_validate_submission_rejects_missing_cycle(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "Cycle not found"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "cycle_not_found")

    def test_validate_submission_rejects_ineligible_membership(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "not eligible to submit"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=datetime(2026, 3, 1, 9, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "membership_ineligible")

    def test_validate_submission_rejects_outside_cycle(self):
        with self.assertRaisesRegex(
            SubmissionValidationError, "Outside the cycle date range"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=datetime(2026, 3, 8, 20, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "outside_cycle_range")

    def test_validate_submission_rejects_duplicate(self):
        existing_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        with self.assertRaisesRegex(
            SubmissionValidationError, "already been recorded"
        ) as context:
            validate_submission(
                cycle_id="c1",
                participant_id="p1",
                points=3,
                submitted_at=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
                memberships=[TEST_MEMBERSHIP],
                cycles=[TEST_CYCLE],
                submissions=[existing_submission],
                tz=BERLIN,
            )

        self.assertEqual(context.exception.code, "duplicate_submission")
