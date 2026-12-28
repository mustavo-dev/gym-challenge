import unittest

from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.archive_timeline import build_archive_timeline, validate_archive_consistency
from src.gymchallenge.models import Membership, Submission
from src.gymchallenge.lifecycle_evaluator import LifecycleTransition, evaluate_lifecycle
from src.gymchallenge.scoring_engine import compute_daily_scores, DailyScore


BERLIN = ZoneInfo("Europe/Berlin")


def at(day, hour=12, minute=0):
    return datetime(
        2026, 3, day, hour, minute,
        tzinfo=BERLIN,
    )


def event(event_type, created_at, participant_id="p1"):
    return {
        "participant_id": participant_id,
        "event_type": event_type,
        "created_at": created_at,
    }


class TestArchiveTimeline(unittest.TestCase):

    def test_participant_without_events_is_not_archived(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[],
            as_of=at(10),
        )

        self.assertFalse(timeline.is_archived_at(at(5)))
        self.assertFalse(
            timeline.is_exempt_on(date(2026, 3, 5), BERLIN)
        )
        self.assertEqual(timeline.restoration_score_days(BERLIN), set())

    def test_reconstructs_archive_and_restore_period(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_restored", at(6, 9)),
                event("participant_archived", at(3, 15)),
            ],
            as_of=at(10),
        )

        cases = [
            (at(3, 14), False),
            (at(3, 15), True),
            (at(5, 21), True),
            (at(6, 8), True),
            (at(6, 9), False),
        ]

        for timestamp, expected in cases:
            with self.subTest(timestamp=timestamp):
                self.assertEqual(
                    timeline.is_archived_at(timestamp),
                    expected,
                )

        self.assertEqual(
            timeline.restoration_score_days(BERLIN),
            {date(2026, 3, 5)},
        )

    def test_archive_before_cutoff_exempts_missed_day(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_archived", at(5, 11, 59)),
            ],
            as_of=at(10),
        )

        self.assertFalse(
            timeline.is_exempt_on(date(2026, 3, 3), BERLIN)
        )
        self.assertTrue(
            timeline.is_exempt_on(date(2026, 3, 4), BERLIN)
        )
        self.assertTrue(
            timeline.is_exempt_on(date(2026, 3, 5), BERLIN)
        )

    def test_archive_at_or_after_cutoff_preserves_completed_day(self):
        for timestamp in (at(5), at(5, 15)):
            with self.subTest(timestamp=timestamp):
                timeline = build_archive_timeline(
                    participant_id="p1",
                    events=[
                        event("participant_archived", timestamp),
                    ],
                    as_of=at(10),
                )

                self.assertFalse(
                    timeline.is_exempt_on(date(2026, 3, 4), BERLIN)
                )
                self.assertTrue(
                    timeline.is_exempt_on(date(2026, 3, 5), BERLIN)
                )

    def test_restore_during_window_resumes_accountability(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_archived", at(3, 15)),
                event("participant_restored", at(6, 11)),
            ],
            as_of=at(10),
        )

        self.assertTrue(
            timeline.is_exempt_on(date(2026, 3, 4), BERLIN)
        )
        self.assertFalse(
            timeline.is_exempt_on(date(2026, 3, 5), BERLIN)
        )
        self.assertEqual(
            timeline.restoration_score_days(BERLIN),
            {date(2026, 3, 5)},
        )

    def test_restore_at_cutoff_does_not_change_closed_day(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_archived", at(3, 15)),
                event("participant_restored", at(6)),
            ],
            as_of=at(10),
        )

        self.assertTrue(
            timeline.is_exempt_on(date(2026, 3, 5), BERLIN)
        )
        self.assertFalse(
            timeline.is_exempt_on(date(2026, 3, 6), BERLIN)
        )
        self.assertEqual(
            timeline.restoration_score_days(BERLIN),
            {date(2026, 3, 6)},
        )

    def test_ignores_unrelated_and_future_events(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_archived", at(3), "p2"),
                event("dataset_reset", at(4)),
                event("participant_archived", at(8)),
            ],
            as_of=at(7),
        )

        self.assertEqual(timeline.transitions, ())

    def test_repeated_events_do_not_create_extra_transitions(self):
        timeline = build_archive_timeline(
            participant_id="p1",
            events=[
                event("participant_archived", at(3)),
                event("participant_archived", at(4)),
                event("participant_restored", at(5)),
                event("participant_restored", at(6)),
            ],
            as_of=at(10),
        )

        self.assertEqual(len(timeline.transitions), 2)
        self.assertEqual(
            timeline.restoration_score_days(BERLIN),
            {date(2026, 3, 5)},
        )
        self.assertFalse(timeline.is_archived_at(at(10)))

    def test_archive_period_exempts_missed_day_penalties(self):
        tz = ZoneInfo("Europe/Berlin")

        events = [
            {
                "participant_id": "p1",
                "event_type": "participant_archived",
                "created_at": datetime(2026, 3, 3, 11, 0, tzinfo=tz),
            },
            {
                "participant_id": "p1",
                "event_type": "participant_restored",
                "created_at": datetime(2026, 3, 5, 11, 0, tzinfo=tz),
            },
        ]

        timeline = build_archive_timeline(
            participant_id="p1",
            events=events,
            as_of=datetime(2026, 3, 5, 21, 0, tzinfo=tz),
        )

        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 2, 21, 0, tzinfo=tz),
                points=5,
                source="ui",
            )
        ]

        daily = compute_daily_scores(
            participant_ids=["p1", "p2"],
            submissions=submissions,
            tz=tz,
            cycle_start=date(2026, 3, 1),
            cycle_end=date(2026, 3, 5),
            missing_points=-3,
            pending_score_day=date(2026, 3, 5),
            archive_timelines={"p1": timeline},
        )

        self.assertEqual(
            daily["p1"],
            {
                date(2026, 3, 1): DailyScore(-3, False),
                date(2026, 3, 2): DailyScore(5, True),
                date(2026, 3, 3): DailyScore(0, False),
                date(2026, 3, 4): DailyScore(-3, False),
                date(2026, 3, 5): DailyScore(0, False),
            },
        )

        self.assertEqual(
            daily["p2"],
            {
                date(2026, 3, 1): DailyScore(-3, False),
                date(2026, 3, 2): DailyScore(-3, False),
                date(2026, 3, 3): DailyScore(-3, False),
                date(2026, 3, 4): DailyScore(-3, False),
                date(2026, 3, 5): DailyScore(0, False),
            },
        )

    def test_archive_and_restoration_respect_lifecycle_state(self):
        tz = ZoneInfo("Europe/Berlin")
        as_of = datetime(2026, 3, 11, 12, 0, tzinfo=tz)

        memberships = [
            Membership(
                cycle_id="c1",
                participant_id=pid,
                active_in_cycle=True,
                joined_at=datetime(2026, 3, join_day, 19, 0, tzinfo=tz),
                left_at=None,
                inactive_reason=None,
                inactive_effective_score_day=None,
            )
            for pid, join_day in [("p1", 2), ("p2", 1)]
        ]

        timelines = {}

        for membership in memberships:
            pid = membership.participant_id

            timelines[pid] = build_archive_timeline(
                participant_id=pid,
                events=[
                    {
                        "participant_id": pid,
                        "event_type": "participant_archived",
                        "created_at": datetime(2026, 3, 5, 13, 0, tzinfo=tz),
                    },
                    {
                        "participant_id": pid,
                        "event_type": "participant_restored",
                        "created_at": datetime(2026, 3, 8, 9, 0, tzinfo=tz),
                    },
                ],
                as_of=as_of,
            )

        daily = compute_daily_scores(
            participant_ids=["p1", "p2"],
            submissions=[
                Submission(
                    submission_id="s1",
                    cycle_id="c1",
                    participant_id="p2",
                    submitted_at=datetime(2026, 3, 9, 21, 0, tzinfo=tz),
                    points=5,
                    source="ui",
                )
            ],
            tz=tz,
            cycle_start=date(2026, 3, 1),
            cycle_end=date(2026, 3, 14),
            missing_points=-3,
            archive_timelines=timelines,
        )

        active_transitions = evaluate_lifecycle(
            membership=memberships[0],
            daily=daily,
            cycle_start=date(2026, 3, 1),
            cycle_end=date(2026, 3, 14),
            as_of=as_of,
            tz=tz,
            archive_timeline=timelines["p1"],
        )

        inactive_transitions = evaluate_lifecycle(
            membership=memberships[1],
            daily=daily,
            cycle_start=date(2026, 3, 1),
            cycle_end=date(2026, 3, 14),
            as_of=as_of,
            tz=tz,
            archive_timeline=timelines["p2"],
        )

        self.assertEqual(
            active_transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 11),
                )
            ],
        )

        self.assertEqual(
            inactive_transitions,
            [
                LifecycleTransition(
                    participant_id="p2",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                ),
                LifecycleTransition(
                    participant_id="p2",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 9),
                ),
            ],
        )

    def test_validate_archive_consistency(self):
        archive_event = {
            "participant_id": "p1",
            "event_type": "participant_archived",
            "created_at": datetime(2026, 3, 5, 13, 0, tzinfo=BERLIN),
        }

        restore_event = {
            "participant_id": "p1",
            "event_type": "participant_restored",
            "created_at": datetime(2026, 3, 7, 9, 0, tzinfo=BERLIN),
        }

        cases = [
            (False, [], True),
            (True, [archive_event], True),
            (False, [archive_event, restore_event], True),
            (True, [], False),
            (False, [archive_event], False),
            (True, [archive_event, restore_event], False),
        ]

        for archived, events, expected_valid in cases:
            with self.subTest(
                archived=archived,
                events=events,
                expected_valid=expected_valid,
            ):
                rows = [
                    {
                        "participant_id": "p1",
                        "archived": archived,
                    }
                ]

                if expected_valid:
                    validate_archive_consistency(
                        participant_rows=rows,
                        events=events,
                        participant_ids=["p1"],
                    )
                else:
                    with self.assertRaisesRegex(
                        ValueError,
                        "Archive history mismatch for participant 'p1'",
                    ):
                        validate_archive_consistency(
                            participant_rows=rows,
                            events=events,
                            participant_ids=["p1"],
                        )
