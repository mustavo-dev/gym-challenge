import unittest

from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.archive_timeline import build_archive_timeline
from src.gymchallenge.models import Cycle, Membership, Submission
from src.gymchallenge.submission_ops import(
    has_duplicate_submission,
    filter_valid_submissions,
    validate_submission_points,
    validate_submission,
    SubmissionValidationError,
)

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 7),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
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

    def test_filter_valid_submissions_accepts_valid_submission(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission])

    def test_filter_valid_submissions_rejects_invalid_points(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=6,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_skips_invalid_and_accepts_valid(self):
        invalid_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=6,
            source="manual",
        )

        valid_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 5, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        submissions=[invalid_submission, valid_submission]

        result = filter_valid_submissions(
            submissions=submissions,
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [valid_submission])

    def test_filter_valid_submission_keeps_earliest_duplicate(self):
        early_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        late_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 5, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        submissions = [late_submission, early_submission]

        result = filter_valid_submissions(
            submissions=submissions,
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [early_submission])

    def test_filter_valid_submissions_rejects_future_submission(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 7, 20, 30, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_accepts_exact_as_of_timestamp(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission])

    def test_filter_valid_submission_rejects_naive_as_of(self):
        with self.assertRaisesRegex(ValueError, "as_of must be timezone-aware"):
            filter_valid_submissions(
            submissions=[],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 7, 21, 00),
            tz=BERLIN,
        )

    def test_filter_valid_submissions_rejects_naive_submission_timestamp(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00),
            points=3,
            source="manual",
        )

        with self.assertRaisesRegex(ValueError, "submitted_at must be timezone-aware"):
            filter_valid_submissions(
                submissions=[submission],
                memberships=[TEST_MEMBERSHIP],
                cycle=TEST_CYCLE,
                as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
                tz=BERLIN,
            )

    def test_filter_valid_submissions_rejects_naive_future_timestamp(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00),
            points=3,
            source="manual",
        )

        with self.assertRaisesRegex(ValueError, "submitted_at must be timezone-aware"):
            filter_valid_submissions(
                submissions=[submission],
                memberships=[TEST_MEMBERSHIP],
                cycle=TEST_CYCLE,
                as_of=datetime(2026, 3, 6, 21, 00, tzinfo=BERLIN),
                tz=BERLIN,
            )

    def test_filter_valid_submissions_sorts_across_dst_transition(self):
        dst_cycle = Cycle(
            cycle_id="c1",
            name="DST Test Cycle",
            start_day=date(2026, 10, 24),
            end_day=date(2026, 10, 26),
            created_at=datetime(2026, 10, 24, 19, 00, tzinfo=BERLIN),
        )

        dst_membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 10, 24, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        early_submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 10, 25, 2, 45, tzinfo=BERLIN, fold=0),
            points=3,
            source="manual",
        )

        late_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 10, 25, 2, 15, tzinfo=BERLIN, fold=1),
            points=5,
            source="manual",
        )

        submissions = [late_submission, early_submission]

        result = filter_valid_submissions(
            submissions=submissions,
            memberships=[dst_membership],
            cycle=dst_cycle,
            as_of=datetime(2026, 10, 25, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [early_submission])

    def test_filter_valid_submissions_excludes_future_submission_across_dst(self):
        dst_cycle = Cycle(
            cycle_id="c1",
            name="DST Test Cycle",
            start_day=date(2026, 10, 24),
            end_day=date(2026, 10, 26),
            created_at=datetime(2026, 10, 24, 19, 00, tzinfo=BERLIN),
        )

        dst_membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 10, 24, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        late_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 10, 25, 2, 15, tzinfo=BERLIN, fold=1),
            points=5,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[late_submission],
            memberships=[dst_membership],
            cycle=dst_cycle,
            as_of=datetime(2026, 10, 25, 2, 45, tzinfo=BERLIN, fold=0),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_excludes_other_cycle(self):
        other_cycle_membership = Membership(
            cycle_id="c2",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        other_cycle_submission = Submission(
            submission_id="s1",
            cycle_id="c2",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        valid_submission = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 5, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[other_cycle_submission, valid_submission],
            memberships=[TEST_MEMBERSHIP, other_cycle_membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [valid_submission])

    def test_filter_valid_submissions_excludes_submission_before_joining(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 7, 21, 30, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_excludes_submission_after_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 30, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_preserves_submission_before_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 20, 30, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission])

    def test_filter_valid_submissions_accepts_exact_join_timestamp(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission])

    def test_filter_submissions_excludes_exact_departure_timestamp(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_accepts_inactive_member_submission(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason="auto",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission])

    def test_filter_valid_submissions_excludes_non_member(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p2",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_excludes_closed_window(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_excludes_outside_cycle_range(self):
        submission = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 8, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission],
            memberships=[TEST_MEMBERSHIP],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 9, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [])

    def test_filter_valid_submissions_preserves_multiple_valid_submissions(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 20, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        submission_one = Submission(
            submission_id="s1",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 6, 21, 00, tzinfo=BERLIN),
            points=3,
            source="manual",
        )

        submission_two = Submission(
            submission_id="s2",
            cycle_id="c1",
            participant_id="p2",
            submitted_at=datetime(2026, 3, 6, 21, 5, tzinfo=BERLIN),
            points=5,
            source="manual",
        )

        submission_three = Submission(
            submission_id="s3",
            cycle_id="c1",
            participant_id="p1",
            submitted_at=datetime(2026, 3, 7, 21, 00, tzinfo=BERLIN),
            points=-3,
            source="manual",
        )

        result = filter_valid_submissions(
            submissions=[submission_three, submission_one, submission_two],
            memberships=[TEST_MEMBERSHIP, membership],
            cycle=TEST_CYCLE,
            as_of=datetime(2026, 3, 8, 9, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(result, [submission_one, submission_two, submission_three])

    def test_filter_valid_submissions_respects_archive_history(self):
        tz = ZoneInfo("Europe/Berlin")

        cycle = Cycle(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
            created_at=datetime(2026, 3, 1, 19, 0, tzinfo=tz),
        )

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 0, tzinfo=tz),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        events = [
            {
                "participant_id": "p1",
                "event_type": "participant_archived",
                "created_at": datetime(2026, 3, 2, 21, 0, tzinfo=tz),
            },
            {
                "participant_id": "p1",
                "event_type": "participant_restored",
                "created_at": datetime(2026, 3, 2, 22, 0, tzinfo=tz),
            },
        ]

        as_of = datetime(2026, 3, 3, 12, 0, tzinfo=tz)

        timeline = build_archive_timeline(
            participant_id="p1",
            events=events,
            as_of=as_of,
        )

        submissions = [
            Submission(
                submission_id=submission_id,
                cycle_id="c1",
                participant_id="p1",
                submitted_at=timestamp,
                points=3,
                source="ui",
            )
            for submission_id, timestamp in [
                ("s1", datetime(2026, 3, 1, 21, 0, tzinfo=tz)),
                ("s2", datetime(2026, 3, 2, 21, 0, tzinfo=tz)),
                ("s3", datetime(2026, 3, 2, 22, 0, tzinfo=tz)),
            ]
        ]

        result = filter_valid_submissions(
            submissions=submissions,
            memberships=[membership],
            cycle=cycle,
            as_of=as_of,
            tz=tz,
            archive_timelines={"p1": timeline},
        )

        self.assertEqual(result, [submissions[0], submissions[2]])
