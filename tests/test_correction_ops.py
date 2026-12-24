import unittest

from datetime import date, datetime
from dataclasses import replace
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership
from src.gymchallenge.correction_ops import CorrectionValidationError, validate_correction

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="spring26",
    name="Spring 2026",
    start_day=date(2026, 3, 10),
    end_day=date(2026, 3, 30),
    created_at=datetime(2026, 3, 10, 19, 00, tzinfo=BERLIN),
    active=True,
)

TEST_MEMBERSHIP = Membership(
    cycle_id="spring26",
    participant_id="walker-luke-01",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 10, 20, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

class TestCorrectionOps(unittest.TestCase):
    def setUp(self) -> None:
        self.correction_args = dict(
            cycle_id="spring26",
            participant_id="walker-luke-01",
            score_day=date(2026, 3, 10),
            new_points=3,
            reason="Incorrect points submitted",
            created_at=datetime(2026, 3, 11, 12, 00, tzinfo=BERLIN),
            memberships=[TEST_MEMBERSHIP],
            cycles=[TEST_CYCLE],
            tz=BERLIN,
        )

    def test_validate_correction_accepts_completed_score_day(self):
        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_rejects_points_above_maximum(self):
        self.correction_args["new_points"] = 6

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "invalid_points")

    def test_validate_correction_rejects_points_below_minimum(self):
        self.correction_args["new_points"] = -4

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "invalid_points")

    def test_validate_correction_rejects_empty_reason(self):
        self.correction_args["reason"] = ""

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "reason_required")

    def test_validate_correction_rejects_whitespace_reason(self):
        self.correction_args["reason"] = "  "

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "reason_required")

    def test_validate_correction_rejects_unknown_cycle(self):
        self.correction_args["cycles"] = []

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "cycle_not_found")

    def test_validate_correction_rejects_non_member(self):
        self.correction_args["participant_id"] = "unknown-participant"

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "membership_not_found")

    def test_validate_correction_rejects_day_before_cycle(self):
        self.correction_args["score_day"] = date(2026, 3, 9)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "outside_cycle_range")

    def test_validate_correction_rejects_day_after_cycle(self):
        self.correction_args["score_day"] = date(2026, 3, 31)
        self.correction_args["created_at"] = datetime(2026, 4, 1, 12, 00, tzinfo=BERLIN)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "outside_cycle_range")

    def test_validate_correction_rejects_open_score_day(self):
        self.correction_args["created_at"] = datetime(2026, 3, 11, 11, 59, tzinfo=BERLIN)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "score_day_not_completed")

    def test_validate_correction_rejects_future_score_day(self):
        self.correction_args["score_day"] = date(2026, 3, 12)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "score_day_not_completed")

    def test_validate_correction_rejects_day_before_membership(self):
        self.correction_args["memberships"] = [
            replace(
                TEST_MEMBERSHIP,
                joined_at=datetime(2026, 3, 11, 12, 00, tzinfo=BERLIN)
            )
        ]
        self.correction_args["created_at"] = datetime(2026, 3, 12, 12, 00, tzinfo=BERLIN)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "membership_ineligible")

    def test_validate_correction_rejects_day_after_membership(self):
        self.correction_args["memberships"] = [
            replace(
                TEST_MEMBERSHIP,
                left_at=datetime(2026, 3, 11, 12, 00, tzinfo=BERLIN)
            )
        ]
        self.correction_args["score_day"] = date(2026, 3, 11)
        self.correction_args["created_at"] = datetime(2026, 3, 12, 12, 00, tzinfo=BERLIN)

        with self.assertRaises(CorrectionValidationError) as context:
            validate_correction(**self.correction_args)

        self.assertEqual(context.exception.code, "membership_ineligible")

    def test_validate_correction_accepts_first_eligible_day(self):
        self.correction_args["memberships"] = [
            replace(
                TEST_MEMBERSHIP,
                joined_at=datetime(2026, 3, 11, 9, 00, tzinfo=BERLIN)
            )
        ]

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_accepts_last_eligible_day(self):
        self.correction_args["memberships"] = [
            replace(
                TEST_MEMBERSHIP,
                left_at=datetime(2026, 3, 11, 12, 00, tzinfo=BERLIN)
            )
        ]
        self.correction_args["created_at"] = datetime(2026, 3, 12, 12, 00, tzinfo=BERLIN)

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_accepts_minimum_points(self):
        self.correction_args["new_points"] = -3

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_accepts_maximum_points(self):
        self.correction_args["new_points"] = 5

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_accepts_closed_cycle(self):
        self.correction_args["score_day"] = date(2026, 3, 30)
        self.correction_args["created_at"] = datetime(2026, 3, 31, 12, 00, tzinfo=BERLIN)

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_uses_configured_timezone(self):
        self.correction_args["created_at"] = datetime.fromisoformat("2026-03-11T11:00:00+00:00")

        self.assertIsNone(validate_correction(**self.correction_args))

    def test_validate_correction_requires_timezone_aware_timestamp(self):
        self.correction_args["created_at"] = datetime(2026, 3, 11, 12, 00)

        with self.assertRaises(ValueError):
            validate_correction(**self.correction_args)
