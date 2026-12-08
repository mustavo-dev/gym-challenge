import unittest
from datetime import date, datetime
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from unittest.mock import patch

from src.gymchallenge.models import Membership
from src.ui.services.submit_ui_service import get_submit_page_context

BERLIN = ZoneInfo("Europe/Berlin")

class SubmitUiServiceTests(unittest.TestCase):
    def test_submit_choices_exclude_departed_members(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_departed = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=datetime.fromisoformat("2026-03-05T20:30:00+01:00"),
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_departed,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Departed", "last_name": "Participant", "archived": False},
        ]

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.ui.services.submit_ui_service.datetime",
        ) as mock_datetime:
            mock_datetime.now.return_value = fake_now

            context = get_submit_page_context()

        participant_choices = context["participant_choices"]

        participant_ids = []

        for participant in participant_choices:
            participant_id = participant["participant_id"]
            participant_ids.append(participant_id)

        self.assertEqual(participant_ids, ["p1"])

    def test_submit_choices_include_inactive_members(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_inactive = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=False,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason="Auto-Inactive",
            inactive_effective_score_day=date(2026, 3, 5),
        )

        memberships = [
            membership_active,
            membership_inactive,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Inactive", "last_name": "Participant", "archived": False},
        ]

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.ui.services.submit_ui_service.datetime",
        ) as mock_datetime:
            mock_datetime.now.return_value = fake_now

            context = get_submit_page_context()

        participant_choices = context["participant_choices"]

        participant_ids = []

        for participant in participant_choices:
            participant_id = participant["participant_id"]
            participant_ids.append(participant_id)

        self.assertEqual(participant_ids, ["p1", "p2"])

    def test_submit_choices_exclude_future_members(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_future = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-06T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_future,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Future", "last_name": "Participant", "archived": False},
        ]

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.ui.services.submit_ui_service.datetime",
        ) as mock_datetime:
            mock_datetime.now.return_value = fake_now

            context = get_submit_page_context()

        participant_choices = context["participant_choices"]

        participant_ids = []

        for participant in participant_choices:
            participant_id = participant["participant_id"]
            participant_ids.append(participant_id)

        self.assertEqual(participant_ids, ["p1"])

    def test_submit_choices_exclude_archived_participants(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_archived = Membership(
            cycle_id="c1",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_archived,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Archived", "last_name": "Participant", "archived": True},
        ]

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.ui.services.submit_ui_service.datetime",
        ) as mock_datetime:
            mock_datetime.now.return_value = fake_now

            context = get_submit_page_context()

        participant_choices = context["participant_choices"]

        participant_ids = []

        for participant in participant_choices:
            participant_id = participant["participant_id"]
            participant_ids.append(participant_id)

        self.assertEqual(participant_ids, ["p1"])

    def test_submit_choices_exclude_other_cycle_members(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        membership_active = Membership(
            cycle_id="c1",
            participant_id="p1",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        membership_other_cycle = Membership(
            cycle_id="c2",
            participant_id="p2",
            active_in_cycle=True,
            joined_at=datetime.fromisoformat("2026-03-01T20:00:00+01:00"),
            left_at=None,
            inactive_reason=None,
            inactive_effective_score_day=None,
        )

        memberships = [
            membership_active,
            membership_other_cycle,
        ]

        active_cycle = SimpleNamespace(
            cycle_id="c1",
            name="Test Cycle",
            start_day=date(2026, 3, 1),
            end_day=date(2026, 3, 7),
        )

        participant_rows = [
            {"participant_id": "p1", "first_name": "Active", "last_name": "Participant", "archived": False},
            {"participant_id": "p2", "first_name": "Upcoming", "last_name": "Participant", "archived": False},
        ]

        with patch(
            "src.ui.services.submit_ui_service.load_memberships",
            return_value=memberships,
        ), patch(
            "src.ui.services.submit_ui_service.load_cycles",
            return_value=[active_cycle],
        ), patch(
            "src.ui.services.submit_ui_service.load_list",
            side_effect=[[], [], participant_rows],
        ), patch(
            "src.ui.services.submit_ui_service.get_ui_timezone",
            return_value=BERLIN,
        ), patch(
            "src.ui.services.submit_ui_service.datetime",
        ) as mock_datetime:
            mock_datetime.now.return_value = fake_now

            context = get_submit_page_context()

        participant_choices = context["participant_choices"]

        participant_ids = []

        for participant in participant_choices:
            participant_id = participant["participant_id"]
            participant_ids.append(participant_id)

        self.assertEqual(participant_ids, ["p1"])