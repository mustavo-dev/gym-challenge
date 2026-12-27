import os
import tempfile
import unittest

from unittest.mock import patch

from datetime import date, datetime
from zoneinfo import ZoneInfo

from src.gymchallenge.models import Cycle, Membership, MembershipEvent, Submission
from src.gymchallenge.lifecycle_evaluator import LifecycleTransition
from src.gymchallenge.lifecycle_service import(
    collect_lifecycle_transitions,
    reconcile_cycle_lifecycle,
    reconcile_membership_state,
)
from src.gymchallenge.storage_json import load_list, save_list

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
            ),
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 11),
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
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

    def test_reconciles_mixed_transitions_in_chronological_order(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_reactivate_submission",
                effective_score_day=date(2026, 3, 4),
            )
        ]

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
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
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
                inactive_reason="manual",
                inactive_effective_score_day=None,
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reactivation_takes_precedence_on_same_score_day(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_reactivate_submission",
                effective_score_day=date(2026, 3, 3),
            )
        ]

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
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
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
                inactive_reason="manual",
                inactive_effective_score_day=None,
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_manual_reactivation_takes_precedence_on_same_score_day(self):
        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_reactivate",
                effective_score_day=date(2026, 3, 3),
                reason="Administrative reactivation",
                created_at=datetime(2026, 3, 3, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            ),
            MembershipEvent(
                event_id="e2",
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
            as_of=datetime(2026, 3, 4, 12, 00, tzinfo=BERLIN),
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
                inactive_reason="manual",
                inactive_effective_score_day=None,
            )
        )
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciliation_ignores_unrelated_transitions_and_events(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
            ),
            LifecycleTransition(
                participant_id="p2",
                event_type="auto_reactivate_submission",
                effective_score_day=date(2026, 3, 6),
            )
        ]

        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p2",
                event_type="manual_reactivate",
                effective_score_day=date(2026, 3, 6),
                reason="Administrative reactivation",
                created_at=datetime(2026, 3, 6, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            ),
            MembershipEvent(
                event_id="e2",
                cycle_id="c2",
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
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciliation_ignores_manual_events_created_after_as_of(self):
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
                created_at=datetime(2026, 3, 8, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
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
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciliation_ignores_future_effective_score_days(self):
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
                effective_score_day=date(2026, 3, 8),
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
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciliation_respects_effective_score_day_cutoff(self):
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
                effective_score_day=date(2026, 3, 7),
                reason="Administrative reactivation",
                created_at=datetime(2026, 3, 6, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        before_cutoff = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 7, 10, 59, tzinfo=ZoneInfo("UTC")),
            tz=BERLIN,
        )

        at_cutoff = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 7, 11, 00, tzinfo=ZoneInfo("UTC")),
            tz=BERLIN,
        )

        self.assertEqual(
            before_cutoff,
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
        self.assertEqual(
            at_cutoff,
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

    def test_reconciliation_preserves_membership_without_transitions(self):
        updated_membership = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=[],
            events=[],
            as_of=datetime(2026, 3, 2, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(updated_membership, TEST_MEMBERSHIP)
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_repeated_membership_reconciliation_is_idempotent(self):
        transitions = [
            LifecycleTransition(
                participant_id="p1",
                event_type="auto_inactive",
                effective_score_day=date(2026, 3, 5),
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

        first_reconciliation = reconcile_membership_state(
            membership=TEST_MEMBERSHIP,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 12, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        second_reconciliation = reconcile_membership_state(
            membership=first_reconciliation,
            transitions=transitions,
            events=events,
            as_of=datetime(2026, 3, 12, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(
            first_reconciliation,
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
        self.assertEqual(second_reconciliation, first_reconciliation)
        self.assertEqual(len(transitions), 3)
        self.assertEqual(len(events), 1)
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_reconciliation_repairs_stale_automatic_inactivity(self):
        stale_membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=TEST_MEMBERSHIP.joined_at,
            left_at=None,
            inactive_reason="auto",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        updated_membership = reconcile_membership_state(
            membership=stale_membership,
            transitions=[],
            events=[],
            as_of=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(updated_membership, TEST_MEMBERSHIP)
        self.assertFalse(stale_membership.active_in_cycle)
        self.assertEqual(stale_membership.inactive_reason, "auto")
        self.assertEqual(stale_membership.inactive_effective_score_day, date(2026, 3, 5))

    def test_reconciliation_rejects_manual_inactivity_without_event(self):
        manual_membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=TEST_MEMBERSHIP.joined_at,
            left_at=None,
            inactive_reason="manual",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        with self.assertRaisesRegex(ValueError, "Manual inactivity event not found"):
            reconcile_membership_state(
                membership=manual_membership,
                transitions=[],
                events=[],
                as_of=datetime(2026, 3, 7, 12, 00, tzinfo=BERLIN),
                tz=BERLIN
            )
        self.assertFalse(manual_membership.active_in_cycle)
        self.assertEqual(manual_membership.inactive_reason, "manual")
        self.assertEqual(manual_membership.inactive_effective_score_day, date(2026, 3, 5))

    def test_reconciliation_reconstructs_valid_manual_inactivity(self):
        manual_membership = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=False,
            joined_at=TEST_MEMBERSHIP.joined_at,
            left_at=None,
            inactive_reason="manual",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        events = [
            MembershipEvent(
                event_id="e1",
                cycle_id="c1",
                participant_id="p1",
                event_type="manual_inactive",
                effective_score_day=date(2026, 3, 5),
                reason="Administrative inactivity",
                created_at=datetime(2026, 3, 4, 12, 00, tzinfo=BERLIN),
                actor="test-admin",
            )
        ]

        before_effective_day = reconcile_membership_state(
            membership=manual_membership,
            transitions=[],
            events=events,
            as_of=datetime(2026, 3, 5, 11, 59, tzinfo=BERLIN),
            tz=BERLIN,
        )

        at_effective_day = reconcile_membership_state(
            membership=manual_membership,
            transitions=[],
            events=events,
            as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
            tz=BERLIN,
        )

        self.assertEqual(before_effective_day, TEST_MEMBERSHIP)
        self.assertEqual(at_effective_day, manual_membership)
        self.assertTrue(TEST_MEMBERSHIP.active_in_cycle)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_effective_score_day)
        self.assertIsNone(TEST_MEMBERSHIP.inactive_reason)

    def test_cycle_reconciliation_persists_automatic_inactivity(self):
        with tempfile.TemporaryDirectory() as td:
            memberships_path = os.path.join(td, "memberships.json")
            submissions_path = os.path.join(td, "submissions.json")
            events_path = os.path.join(td, "membership_events.json")

            membership_row = {
                "cycle_id": TEST_MEMBERSHIP.cycle_id,
                "participant_id": TEST_MEMBERSHIP.participant_id,
                "active_in_cycle": TEST_MEMBERSHIP.active_in_cycle,
                "joined_at": TEST_MEMBERSHIP.joined_at.isoformat(),
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }

            save_list(memberships_path, [membership_row])
            save_list(submissions_path, [])
            save_list(events_path, [])

            with patch(
                "src.gymchallenge.lifecycle_service.data_path",
                side_effect=lambda filename: os.path.join(td, filename),
            ):
                written = reconcile_cycle_lifecycle(
                    cycle=TEST_CYCLE,
                    as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
                    tz=BERLIN
                )

            membership_rows = load_list(memberships_path)
            event_rows = load_list(events_path)

            expected_membership_row = {
                **membership_row,
                "active_in_cycle": False,
                "inactive_reason": "auto",
                "inactive_effective_score_day": "2026-03-05",
            }

            self.assertEqual(membership_rows, [expected_membership_row])
            self.assertEqual(len(written), 1)
            self.assertEqual(event_rows, written)

            recorded_event = event_rows[0]

            self.assertTrue(recorded_event["event_id"])
            self.assertEqual(recorded_event["cycle_id"], "c1")
            self.assertEqual(recorded_event["participant_id"], "p1")
            self.assertEqual(recorded_event["event_type"], "auto_inactive")
            self.assertEqual(recorded_event["effective_score_day"], "2026-03-05")
            self.assertEqual(recorded_event["reason"], "4 consecutive missed days")
            self.assertEqual(recorded_event["actor"], "system")
            self.assertEqual(
                recorded_event["created_at"],
                "2026-03-05T12:00:00+01:00",
            )

    def test_repeated_cycle_reconciliation_is_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            memberships_path = os.path.join(td, "memberships.json")
            submissions_path = os.path.join(td, "submissions.json")
            events_path = os.path.join(td, "membership_events.json")

            membership_row = {
                "cycle_id": TEST_MEMBERSHIP.cycle_id,
                "participant_id": TEST_MEMBERSHIP.participant_id,
                "active_in_cycle": TEST_MEMBERSHIP.active_in_cycle,
                "joined_at": TEST_MEMBERSHIP.joined_at.isoformat(),
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }

            save_list(memberships_path, [membership_row])
            save_list(submissions_path, [])
            save_list(events_path, [])

            with patch(
                "src.gymchallenge.lifecycle_service.data_path",
                side_effect=lambda filename: os.path.join(td, filename),
            ):
                first_written = reconcile_cycle_lifecycle(
                    cycle=TEST_CYCLE,
                    as_of=datetime(2026, 3, 5, 12, 00, tzinfo=BERLIN),
                    tz=BERLIN,
                )

                first_membership_rows = load_list(memberships_path)
                first_event_rows = load_list(events_path)

                with patch(
                    "src.gymchallenge.lifecycle_service.save_list",
                    wraps=save_list,
                ) as mock_save_list:
                    second_written = reconcile_cycle_lifecycle(
                        cycle=TEST_CYCLE,
                        as_of=datetime(2026, 3, 6, 12, 00, tzinfo=BERLIN),
                        tz=BERLIN,
                    )

            final_membership_rows = load_list(memberships_path)
            final_event_rows = load_list(events_path)

            self.assertEqual(len(first_written), 1)
            self.assertEqual(first_event_rows, first_written)

            self.assertEqual(second_written, [])
            self.assertEqual(len(final_event_rows), 1)
            self.assertEqual(final_event_rows, first_event_rows)

            self.assertEqual(
                final_membership_rows,
                first_membership_rows,
            )

            mock_save_list.assert_not_called()

            expected_membership_row = {
                **membership_row,
                "active_in_cycle": False,
                "inactive_reason": "auto",
                "inactive_effective_score_day": "2026-03-05",
            }

            self.assertEqual(
                final_membership_rows,
                [expected_membership_row],
            )

    def test_cycle_reconciliation_persists_complete_lifecycle(self):
        with tempfile.TemporaryDirectory() as td:
            memberships_path = os.path.join(td, "memberships.json")
            submissions_path = os.path.join(td, "submissions.json")
            events_path = os.path.join(td, "membership_events.json")

            membership_row = {
                "cycle_id": TEST_MEMBERSHIP.cycle_id,
                "participant_id": TEST_MEMBERSHIP.participant_id,
                "active_in_cycle": True,
                "joined_at": TEST_MEMBERSHIP.joined_at.isoformat(),
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }

            unrelated_membership_row = {
                **membership_row,
                "cycle_id": "c2",
            }

            submission_rows = [
                {
                    "submission_id": "s1",
                    "cycle_id": "c1",
                    "participant_id": "p1",
                    "submitted_at": "2026-03-06T21:00:00+01:00",
                    "points": 4,
                    "source": "ui",
                },
                {
                    "submission_id": "s2",
                    "cycle_id": "c1",
                    "participant_id": "p1",
                    "submitted_at": "2026-03-11T21:00:00+01:00",
                    "points": 3,
                    "source": "ui",
                },
                {
                    "submission_id": "s3",
                    "cycle_id": "c1",
                    "participant_id": "p1",
                    "submitted_at": "2026-03-12T21:00:00+01:00",
                    "points": 5,
                    "source": "ui",
                },
            ]

            unrelated_event_row = {
                "event_id": "e1",
                "cycle_id": "c2",
                "participant_id": "p1",
                "event_type": "manual_inactive",
                "effective_score_day": "2026-03-03",
                "reason": "Unrelated cycle event",
                "created_at": "2026-03-03T12:00:00+01:00",
                "actor": "test-admin",
            }

            save_list(
                memberships_path,
                [membership_row, unrelated_membership_row],
            )
            save_list(submissions_path, submission_rows)
            save_list(events_path, [unrelated_event_row])

            with patch(
                "src.gymchallenge.lifecycle_service.data_path",
                side_effect=lambda filename: os.path.join(td, filename),
            ):
                written = reconcile_cycle_lifecycle(
                    cycle=TEST_CYCLE,
                    as_of=datetime(2026, 3, 15, 12, 00, tzinfo=BERLIN),
                    tz=BERLIN,
                )

            membership_rows = load_list(memberships_path)
            event_rows = load_list(events_path)

            expected_transitions = [
                ("auto_inactive", "2026-03-05"),
                ("auto_reactivate_submission", "2026-03-06"),
                ("auto_inactive", "2026-03-11"),
                ("auto_reactivate_submission", "2026-03-11"),
            ]

            actual_transitions = [
                (row["event_type"], row["effective_score_day"])
                for row in written
            ]

            self.assertEqual(actual_transitions, expected_transitions)
            self.assertEqual(len(written), 4)
            self.assertEqual(event_rows, [unrelated_event_row] + written)

            for row in written:
                self.assertEqual(row["cycle_id"], "c1")
                self.assertEqual(row["participant_id"], "p1")
                self.assertEqual(row["actor"], "system")

            expected_membership_row = {
                **membership_row,
                "active_in_cycle": True,
                "inactive_reason": "auto",
                "inactive_effective_score_day": None,
            }

            self.assertEqual(
                membership_rows,
                [expected_membership_row, unrelated_membership_row],
            )
            self.assertEqual(
                load_list(submissions_path),
                submission_rows,
            )

    def test_cycle_reconciliation_recovers_from_membership_save_failure(self):
        with tempfile.TemporaryDirectory() as td:
            memberships_path = os.path.join(td, "memberships.json")
            submissions_path = os.path.join(td, "submissions.json")
            events_path = os.path.join(td, "membership_events.json")

            membership_row = {
                "cycle_id": TEST_MEMBERSHIP.cycle_id,
                "participant_id": TEST_MEMBERSHIP.participant_id,
                "active_in_cycle": True,
                "joined_at": TEST_MEMBERSHIP.joined_at.isoformat(),
                "left_at": None,
                "inactive_reason": None,
                "inactive_effective_score_day": None,
            }

            save_list(memberships_path, [membership_row])
            save_list(submissions_path, [])
            save_list(events_path, [])

            with patch(
                "src.gymchallenge.lifecycle_service.data_path",
                side_effect=lambda filename: os.path.join(td, filename),
            ):
                with patch(
                    "src.gymchallenge.lifecycle_service.save_list",
                    side_effect=OSError("Simulated membership save failure"),
                ):
                    with self.assertRaisesRegex(
                        OSError,
                        "Simulated membership save failure",
                    ):
                        reconcile_cycle_lifecycle(
                            cycle=TEST_CYCLE,
                            as_of=datetime(
                                2026, 3, 5, 12, 00, tzinfo=BERLIN
                            ),
                            tz=BERLIN,
                        )

                interrupted_membership_rows = load_list(memberships_path)
                interrupted_event_rows = load_list(events_path)

                self.assertEqual(
                    interrupted_membership_rows,
                    [membership_row],
                )
                self.assertEqual(len(interrupted_event_rows), 1)
                self.assertEqual(
                    interrupted_event_rows[0]["event_type"],
                    "auto_inactive",
                )
                self.assertEqual(
                    interrupted_event_rows[0]["effective_score_day"],
                    "2026-03-05",
                )

                recovered_written = reconcile_cycle_lifecycle(
                    cycle=TEST_CYCLE,
                    as_of=datetime(2026, 3, 6, 12, 00, tzinfo=BERLIN),
                    tz=BERLIN,
                )

            final_membership_rows = load_list(memberships_path)
            final_event_rows = load_list(events_path)

            expected_membership_row = {
                **membership_row,
                "active_in_cycle": False,
                "inactive_reason": "auto",
                "inactive_effective_score_day": "2026-03-05",
            }

            self.assertEqual(recovered_written, [])
            self.assertEqual(final_event_rows, interrupted_event_rows)
            self.assertEqual(
                final_membership_rows,
                [expected_membership_row],
            )
