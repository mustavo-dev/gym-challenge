import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Membership, MembershipEvent
from src.gymchallenge.scoring_engine import DailyScore
from src.gymchallenge.lifecycle_evaluator import evaluate_lifecycle

BERLIN = ZoneInfo("Europe/Berlin")

class TestLifecycleEvaluator(unittest.TestCase):
    def test_reconstructs_multiple_lifecycle_transitions(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 18):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 8)] = DailyScore(
            points=3,
            participated=True,
        )
        daily["p1"][date(2026, 3, 16)] = DailyScore(
            points=2,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 17)
        as_of = datetime(2026, 3, 17, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
            ("p1", "auto_reactivate_submission", date(2026, 3, 8)),
            ("p1", "auto_inactive", date(2026, 3, 13)),
            ("p1", "auto_reactivate_submission", date(2026, 3, 16)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_four_completed_misses_generate_first_inactivity(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 5):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 5, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_fourth_miss_does_not_trigger_before_window_closes(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 5):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 5, 11, 59, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_reactivation_during_open_scoring_window(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 7):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 6)] = DailyScore(
            points=3,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 6, 20, 5, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
            ("p1", "auto_reactivate_submission", date(2026, 3, 6)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_inactivity_and_reactivation_on_same_day(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 7):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 5)] = DailyScore(
            points=3,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 5, 20, 5, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
            ("p1", "auto_reactivate_submission", date(2026, 3, 5)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_no_inactivity_transition_outside_cycle(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 5):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 4)
        as_of = datetime(2026, 3, 5, 12, 0, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_future_days_do_not_trigger_inactivity(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 8):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 1)] = DailyScore(
            points=3,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 1, 21, 0, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_valid_negative_submission_resets_missed_streak(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 11):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 4)] = DailyScore(
            points=-3,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 10)
        as_of = datetime(2026, 3, 8, 12, 0, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_missed_streak_starts_on_first_eligible_score_day(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-05T15:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 11):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 10)
        as_of = datetime(2026, 3, 9, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 9)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_pre_cycle_enrollment_does_not_count_early_misses(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-02-27T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 8):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 5, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_membership_not_evaluated_before_joining(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-05T10:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 11):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 10)
        as_of = datetime(2026, 3, 5, 8, 0, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_no_inactivity_transition_after_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-04T21:00:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 8):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 8, 12, 0, tzinfo=BERLIN)

        expected_transitions = []

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_preserves_inactivity_transition_before_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-06T21:00:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 8):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 8, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_no_reactivation_transition_after_departure(self):
        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-06T21:00:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        daily = {"p1": {}}

        for day in range(1, 8):
            daily["p1"][date(2026, 3, day)] = DailyScore(
                points=-3,
                participated=False,
            )

        daily["p1"][date(2026, 3, 7)] = DailyScore(
            points=3,
            participated=True,
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 7)
        as_of = datetime(2026, 3, 8, 12, 0, tzinfo=BERLIN)

        expected_transitions = [
            ("p1", "auto_inactive", date(2026, 3, 5)),
        ]

        transitions = evaluate_lifecycle(
            membership=membership,
            daily=daily,
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
        )

        actual_transitions = []

        for transition in transitions:
            actual_transitions.append((
                transition.participant_id,
                transition.event_type,
                transition.effective_score_day,
            ))

        self.assertEqual(actual_transitions, expected_transitions)

    def test_respects_manual_inactive_event(self):
        manual_inactive_event = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[manual_inactive_event],
        )

        self.assertEqual(transitions, [])

    def test_respects_manual_reactivate_event(self):
        manual_inactive_event = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 2),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 2, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        manual_reactivate_event = MembershipEvent(
            event_id="e2",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_reactivate",
            effective_score_day=date(2026, 3, 4),
            reason="Administrative reactivation",
            created_at=datetime(2026, 3, 4, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[manual_inactive_event, manual_reactivate_event],
        )

        self.assertEqual(len(transitions), 1)
        self.assertEqual(transitions[0].participant_id, "p1")
        self.assertEqual(transitions[0].event_type, "auto_inactive")
        self.assertEqual(
            transitions[0].effective_score_day,
            date(2026, 3, 8),
        )

    def test_ignores_unrelated_manual_events(self):
        manual_inactive_event_p2 = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p2",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        manual_inactive_event_c2 = MembershipEvent(
            event_id="e2",
            cycle_id="c2",
            participant_id="p1",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[manual_inactive_event_p2, manual_inactive_event_c2],
        )

        self.assertEqual(len(transitions), 1)
        self.assertEqual(transitions[0].participant_id, "p1")
        self.assertEqual(transitions[0].event_type, "auto_inactive")
        self.assertEqual(
            transitions[0].effective_score_day,
            date(2026, 3, 5),
        )

    def test_ignores_manual_event_created_after_as_of(self):
        manual_inactive_event = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[manual_inactive_event],
        )

        self.assertEqual(len(transitions), 1)
        self.assertEqual(transitions[0].participant_id, "p1")
        self.assertEqual(transitions[0].event_type, "auto_inactive")
        self.assertEqual(
            transitions[0].effective_score_day,
            date(2026, 3, 5),
        )

    def test_manual_reactivation_takes_precedence_on_same_day(self):
        manual_inactive_event = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative inactivity",
            created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        manual_reactivate_event = MembershipEvent(
            event_id="e2",
            cycle_id="c1",
            participant_id="p1",
            event_type="manual_reactivate",
            effective_score_day=date(2026, 3, 3),
            reason="Administrative reactivation",
            created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
            actor="test-admin"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[manual_reactivate_event, manual_inactive_event],
        )

        self.assertEqual(len(transitions), 1)
        self.assertEqual(transitions[0].participant_id, "p1")
        self.assertEqual(transitions[0].event_type, "auto_inactive")
        self.assertEqual(
            transitions[0].effective_score_day,
            date(2026, 3, 7),
        )

    def test_reconstructs_automatic_transitions_independently(self):
        auto_inactive_event = MembershipEvent(
            event_id="e1",
            cycle_id="c1",
            participant_id="p1",
            event_type="auto_inactive",
            effective_score_day=date(2026, 3, 3),
            reason="4 consecutive missed days",
            created_at=datetime(2026, 3, 2, 12, 00, tzinfo=BERLIN),
            actor="system"
        )

        cycle_start = date(2026, 3, 1)
        cycle_end = date(2026, 3, 14)
        as_of = datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN)

        membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = evaluate_lifecycle(
            membership=membership,
            daily={},
            cycle_start=cycle_start,
            cycle_end=cycle_end,
            as_of=as_of,
            tz=BERLIN,
            events=[auto_inactive_event],
        )

        self.assertEqual(len(transitions), 1)
        self.assertEqual(transitions[0].participant_id, "p1")
        self.assertEqual(transitions[0].event_type, "auto_inactive")
        self.assertEqual(
            transitions[0].effective_score_day,
            date(2026, 3, 5),
        )

if __name__ == "__main__":
    unittest.main()
