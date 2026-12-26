import unittest

from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership, MembershipEvent, Submission
from src.gymchallenge.lifecycle_evaluator import LifecycleTransition
from src.gymchallenge.lifecycle_service import(
    collect_lifecycle_transitions,
    reconcile_membership_state,
)

BERLIN = ZoneInfo("Europe/Berlin")

TEST_CYCLE = Cycle(
    cycle_id="c1",
    name="Test Cycle",
    start_day=date(2026, 3, 1),
    end_day=date(2026, 3, 14),
    created_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
    active=True,
)

TEST_MEMBERSHIP = Membership(
    cycle_id="c1",
    participant_id="p1",
    active_in_cycle=True,
    joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
    left_at=None,
    inactive_reason=None,
    inactive_effective_score_day=None,
)

class TestLifecycleService(unittest.TestCase):
    def test_collects_auto_inactive_transition(self):
        transitions = collect_lifecycle_transitions(
            cycle=TEST_CYCLE,
            memberships=[TEST_MEMBERSHIP],
            submissions=[],
            events=[],
            as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                )
            ]
        )

    def test_collects_multiple_lifecycle_transitions(self):
        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 6, 21, 00, tzinfo=BERLIN),
                points=4,
                source="ui"
            ),
            Submission(
                submission_id="s2",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 11, 21, 00, tzinfo=BERLIN),
                points=3,
                source="ui",
            ),
            Submission(
                submission_id="s3",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 12, 21, 00, tzinfo=BERLIN),
                points=5,
                source="ui",
            )
        ]

        transitions = collect_lifecycle_transitions(
            cycle=TEST_CYCLE,
            memberships=[TEST_MEMBERSHIP],
            submissions=submissions,
            events=[],
            as_of=datetime(2026, 3, 15, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5)
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 6),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 11),
                ),
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_reactivate_submission",
                    effective_score_day=date(2026, 3, 11),
                )
            ]
        )

    def test_invalid_submissions_do_not_affect_lifecycle(self):
        submissions = [
            Submission(
                submission_id="s1",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 3, 21, 00, tzinfo=BERLIN),
                points=6,
                source="ui",
            ),
            Submission(
                submission_id="s2",
                cycle_id="c1",
                participant_id="p1",
                submitted_at=datetime(2026, 3, 6, 21, 00, tzinfo=BERLIN),
                points=6,
                source="ui",
            )
        ]

        transitions = collect_lifecycle_transitions(
            cycle=TEST_CYCLE,
            memberships=[TEST_MEMBERSHIP],
            submissions=submissions,
            events=[],
            as_of=datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                )
            ]
        )

    def test_collects_only_selected_cycle_transitions_in_order(self):
        second_membership = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 3, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        unrelated_membership = Membership(
            cycle_id="c2",
            participant_id="p3",
            active_in_cycle=True,
            joined_at=datetime(2026, 3, 1, 19, 00, tzinfo=BERLIN),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        transitions = collect_lifecycle_transitions(
            cycle=TEST_CYCLE,
            memberships=[second_membership, unrelated_membership, TEST_MEMBERSHIP],
            submissions=[],
            events=[],
            as_of=datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 5),
                ),
                LifecycleTransition(
                    participant_id="p2",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 7),
                )
            ]
        )

    def test_respects_manual_membership_events(self):
        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_inactive",
                effective_score_day=date(2026, 3, 2),
                reason="Administrative inactivity",
                created_at=datetime(2026, 3, 2, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            ),
            MembershipEvent(
                event_id="e2",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_reactivate",
                effective_score_day=date(2026, 3, 4),
                reason="Administrative reactivation",
                created_at=datetime(2026, 3, 4, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        transitions = collect_lifecycle_transitions(
            cycle=TEST_CYCLE,
            memberships=[TEST_MEMBERSHIP],
            submissions=[],
            events=events,
            as_of=datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN),
            tz=BERLIN
        )

        self.assertEqual(
            transitions,
            [
                LifecycleTransition(
                    participant_id="p1",
                    event_type="auto_inactive",
                    effective_score_day=date(2026, 3, 8),
                )
            ]
        )

    def test_reconciles_automatically_inactive_memberships(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=[],
            as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            updated_membership,
            Membership(
                cycle_id=TEST_MEMBERSHIP.cycle_id,
                participant_id=TEST_MEMBERSHIP.participant_id,
                active_in_cycle=False,
                joined_at=TEST_MEMBERSHIP.joined_at,
                left_at=TEST_MEMBERSHIP.left_at,
                inactive_reason="auto",
                inactive_effective_score_day=date(2026, 3, 5),
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)

    def test_reconciles_automatically_reactivated_memberships(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
            ),
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_reactivate_submission",
                effective_score_day=date(2026, 3, 6),
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=[],
            as_of=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            updated_membership,
            Membership(
                cycle_id=TEST_MEMBERSHIP.cycle_id,
                participant_id=TEST_MEMBERSHIP.participant_id,
                active_in_cycle=True,
                joined_at=TEST_MEMBERSHIP.joined_at,
                left_at=TEST_MEMBERSHIP.left_at,
                inactive_reason="auto",
                inactive_effective_score_day=None,
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciles_multiple_automatic_lifecycle_transitions(self):
        transitons = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
            ),
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_reactivate_submission",
                effective_score_day=date(2026, 3, 6),
            ),
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 11),
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitons,
            events=[],
            as_of=datetime(2026, 3, 11, 12, 00, tzinfo=BERLIN),
            tz=BERLIN
        )

        self.assertEqual(
            updated_membership,
            Membership(
                cycle_id=TEST_MEMBERSHIP.cycle_id,
                participant_id=TEST_MEMBERSHIP.participant_id,
                active_in_cycle=False,
                joined_at=TEST_MEMBERSHIP.joined_at,
                left_at=TEST_MEMBERSHIP.left_at,
                inactive_reason="auto",
                inactive_effective_score_day=date(2026, 3, 11),
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciles_manual_reactivation_after_auto_inactivity(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
            )
        ]

        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_reactivate",
                effective_score_day=date(2026, 3, 6),
                reason="Administrative reactivation",
                created_at=datetime(2026, 3, 6, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
            tz=BERLIN
        )

        self.assertEqual(
            updated_membership,
            Membership(
                cycle_id=TEST_MEMBERSHIP.cycle_id,
                participant_id=TEST_MEMBERSHIP.participant_id,
                active_in_cycle=True,
                joined_at=TEST_MEMBERSHIP.joined_at,
                left_at=TEST_MEMBERSHIP.left_at,
                inactive_reason="auto",
                inactive_effective_score_day=None,
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciles_manually_inactive_membership(self):
        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_inactive",
                effective_score_day=date(2026, 3, 3),
                reason="Administrative inactivity",
                created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=[],
            events=events,
            as_of=datetime(2026,3, 4, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            updated_membership,
            Membership(
                cycle_id=TEST_MEMBERSHIP.cycle_id,
                participant_id=TEST_MEMBERSHIP.participant_id,
                active_in_cycle=False,
                joined_at=TEST_MEMBERSHIP.joined_at,
                left_at=TEST_MEMBERSHIP.left_at,
                inactive_reason="manual",
                inactive_effective_score_day=date(2026, 3, 3),
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)
