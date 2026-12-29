import unittest

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from src.gymchallenge.demo_data_generator import (
    generate_demo_participants,
    generate_demo_memberships,
    generate_demo_submissions,
    generate_demo_dataset,
)
from src.gymchallenge.loaders import (
    load_cycles,
    load_memberships,
    load_submissions,
)
from src.gymchallenge.scoring_rules import daily_points_in_range
from src.gymchallenge.scoring_time import (
    first_eligible_score_day,
    score_day_for_timestamp,
)


BERLIN = ZoneInfo("Europe/Berlin")
START_DAY = date(2026, 3, 28)
END_DAY = date(2026, 3, 30)
CREATED_AT = datetime(2026, 3, 28, 12, 0, tzinfo=BERLIN)


class TestDemoDataGenerator(unittest.TestCase):

    def generate_dataset(self, **overrides):
        arguments = {
            "cycle_id": "demo26",
            "participant_count": 3,
            "from_day": START_DAY,
            "to_day": END_DAY,
            "seed": 42,
            "miss_rate": 0.0,
            "tz": BERLIN,
        }

        arguments.update(overrides)

        return generate_demo_dataset(**arguments)

    def test_participants_are_deterministic(self):
        a = generate_demo_participants(10, 42, CREATED_AT)
        b = generate_demo_participants(10, 42, CREATED_AT)

        self.assertEqual(a, b)

    def test_participant_count_and_initial_state(self):
        rows = generate_demo_participants(15, 42, CREATED_AT)

        self.assertEqual(len(rows), 15)

        for row in rows:
            self.assertFalse(row["archived"])
            self.assertEqual(
                row["created_at"],
                CREATED_AT.isoformat(),
            )

    def test_participant_ids_are_unique(self):
        rows = generate_demo_participants(500, 42, CREATED_AT)

        participant_ids = {
            row["participant_id"]
            for row in rows
        }

        self.assertEqual(len(participant_ids), 500)

    def test_memberships_match_participants(self):
        participants = generate_demo_participants(
            12, 42, CREATED_AT
        )

        memberships = generate_demo_memberships(
            "demo26",
            participants,
            CREATED_AT,
        )

        self.assertEqual(len(memberships), 12)

        for membership, participant in zip(
            memberships, participants
        ):
            self.assertEqual(
                membership,
                {
                    "cycle_id": "demo26",
                    "participant_id": participant["participant_id"],
                    "active_in_cycle": True,
                    "joined_at": CREATED_AT.isoformat(),
                    "left_at": None,
                    "inactive_reason": None,
                    "inactive_effective_score_day": None,
                },
            )

    def test_submissions_are_deterministic(self):
        participants = generate_demo_participants(
            5, 42, CREATED_AT
        )

        arguments = {
            "cycle_id": "demo26",
            "participant_rows": participants,
            "from_day": START_DAY,
            "to_day": END_DAY,
            "seed": 99,
            "miss_rate": 0.2,
            "tz": BERLIN,
        }

        a = generate_demo_submissions(**arguments)
        b = generate_demo_submissions(**arguments)

        self.assertEqual(a, b)

    def test_dataset_is_deterministic(self):
        a = self.generate_dataset()
        b = self.generate_dataset()

        self.assertEqual(a, b)

    def test_dataset_contains_all_runtime_files(self):
        dataset = self.generate_dataset()

        self.assertEqual(
            set(dataset),
            {
                "cycles.json",
                "participants.json",
                "memberships.json",
                "submissions.json",
                "corrections.json",
                "membership_events.json",
                "system_events.json",
            },
        )

        self.assertEqual(len(dataset["cycles.json"]), 1)
        self.assertEqual(len(dataset["participants.json"]), 3)
        self.assertEqual(len(dataset["memberships.json"]), 3)
        self.assertEqual(len(dataset["submissions.json"]), 9)

        self.assertEqual(dataset["corrections.json"], [])
        self.assertEqual(dataset["membership_events.json"], [])
        self.assertEqual(dataset["system_events.json"], [])

    def test_generated_cycle_and_membership_eligibility(self):
        dataset = self.generate_dataset()

        cycle = load_cycles(dataset["cycles.json"])[0]
        memberships = load_memberships(
            dataset["memberships.json"]
        )

        self.assertEqual(cycle.cycle_id, "demo26")
        self.assertEqual(cycle.name, "Demo demo26")
        self.assertEqual(cycle.start_day, START_DAY)
        self.assertEqual(cycle.end_day, END_DAY)
        self.assertEqual(cycle.created_at, CREATED_AT)

        for membership in memberships:
            self.assertEqual(membership.cycle_id, cycle.cycle_id)
            self.assertTrue(membership.active_in_cycle)
            self.assertEqual(membership.joined_at, CREATED_AT)

            self.assertEqual(
                first_eligible_score_day(
                    membership.joined_at,
                    BERLIN,
                ),
                START_DAY,
            )

    def test_generated_submissions_follow_scoring_rules(self):
        dataset = self.generate_dataset()

        submissions = load_submissions(
            dataset["submissions.json"]
        )

        participant_ids = {
            row["participant_id"]
            for row in dataset["participants.json"]
        }

        expected_days = {
            START_DAY + timedelta(days=offset)
            for offset in range(3)
        }

        expected_entries = {
            (participant_id, score_day)
            for participant_id in participant_ids
            for score_day in expected_days
        }

        actual_entries = set()

        for submission in submissions:
            self.assertEqual(submission.cycle_id, "demo26")
            self.assertIn(
                submission.participant_id,
                participant_ids,
            )

            self.assertTrue(
                daily_points_in_range(submission.points)
            )

            self.assertEqual(submission.source, "demo")

            score_day = score_day_for_timestamp(
                submission.submitted_at,
                BERLIN,
            )

            self.assertIn(score_day, expected_days)

            actual_entries.add(
                (submission.participant_id, score_day)
            )

        self.assertEqual(actual_entries, expected_entries)
        self.assertEqual(len(submissions), len(expected_entries))

        self.assertEqual(
            len({s.submission_id for s in submissions}),
            len(submissions),
        )

    def test_submissions_respect_daylight_saving_time(self):
        dataset = self.generate_dataset()

        submissions = load_submissions(
            dataset["submissions.json"]
        )

        expected_offsets = {
            date(2026, 3, 28): timedelta(hours=1),
            date(2026, 3, 29): timedelta(hours=2),
            date(2026, 3, 30): timedelta(hours=2),
        }

        for submission in submissions:
            self.assertEqual(
                submission.submitted_at.utcoffset(),
                expected_offsets[submission.submitted_at.date()],
            )

    def test_generation_respects_supplied_timezone(self):
        new_york = ZoneInfo("America/New_York")

        dataset = self.generate_dataset(tz=new_york)

        timestamp = datetime.fromisoformat(
            dataset["submissions.json"][0]["submitted_at"]
        )

        self.assertEqual(
            timestamp.utcoffset(),
            timedelta(hours=-4),
        )

        self.assertEqual(
            score_day_for_timestamp(timestamp, new_york),
            START_DAY,
        )

    def test_complete_miss_rate_produces_no_submissions(self):
        dataset = self.generate_dataset(miss_rate=1.0)

        self.assertEqual(dataset["submissions.json"], [])
        self.assertEqual(len(dataset["participants.json"]), 3)
        self.assertEqual(len(dataset["memberships.json"]), 3)

    def test_invalid_generation_parameters(self):
        cases = [
            ({"cycle_id": ""}, "Invalid demo cycle ID"),
            ({"cycle_id": "../data"}, "Invalid demo cycle ID"),
            ({"participant_count": 0}, "Participant count"),
            ({"participant_count": -1}, "Participant count"),
            (
                {"from_day": date(2026, 3, 31)},
                "Invalid demo date range",
            ),
            ({"miss_rate": -0.1}, "Miss rate"),
            ({"miss_rate": 1.1}, "Miss rate"),
            ({"miss_rate": float("nan")}, "Miss rate"),
        ]

        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                with self.assertRaisesRegex(ValueError, message):
                    self.generate_dataset(**overrides)


if __name__ == "__main__":
    unittest.main()
