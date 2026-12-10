import unittest
from datetime import datetime, tzinfo
from zoneinfo import ZoneInfo

from tests.helpers import freeze_time

BERLIN = ZoneInfo("Europe/Berlin")
NEW_YORK = ZoneInfo("America/New_York")

class FreezeTimeTests(unittest.TestCase):
    def test_freeze_time_returns_fixed_timestamp(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)
        original_datetime = datetime

        with freeze_time(fake_now, "datetime.datetime"):
            from datetime import datetime as patched_datetime

            actual_now = patched_datetime.now(BERLIN)

        self.assertEqual(actual_now, fake_now)

        from datetime import datetime as restored_datetime
        self.assertIs(original_datetime, restored_datetime)

    def test_freeze_time_converts_requested_timezone(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)
        expected_now = datetime(2026, 3, 5, 15, 00, tzinfo=NEW_YORK)

        with freeze_time(fake_now, "datetime.datetime"):
            from datetime import datetime as patched_datetime

            actual_now = patched_datetime.now(NEW_YORK)

        self.assertEqual(actual_now, expected_now)
        self.assertEqual(actual_now.tzinfo, NEW_YORK)

    def test_freeze_time_returns_naive_timestamp(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)
        expected_now = datetime(2026, 3, 5, 21, 00)

        with freeze_time(fake_now, "datetime.datetime"):
            from datetime import datetime as patched_datetime

            actual_now = patched_datetime.now()

        self.assertEqual(actual_now, expected_now)
        self.assertEqual(actual_now.tzinfo, None)

    def test_freeze_time_supports_multiple_targets(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)
        original_datetime = datetime

        with freeze_time(
            fake_now,
            "datetime.datetime",
            f"{__name__}.datetime",
        ):
            from datetime import datetime as patched_datetime

            actual_global_now = patched_datetime.now(BERLIN)
            actual_module_now = datetime.now(BERLIN)

        self.assertEqual(actual_global_now, fake_now)
        self.assertEqual(actual_module_now, fake_now)

        from datetime import datetime as restored_datetime
        self.assertIs(original_datetime, restored_datetime)
        self.assertIs(original_datetime, datetime)

    def test_freeze_time_rejects_naive_timestamp(self):
        fake_now = datetime(2026, 3, 5, 21, 00)

        with self.assertRaises(ValueError):
            with freeze_time(fake_now, "datetime.datetime"):
                pass

    def test_freeze_time_rejects_undefined_utc_offset(self):
        class UndefinedOffsetTimezone(tzinfo):
            def utcoffset(self, dt):
                return None

        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=UndefinedOffsetTimezone())

        with self.assertRaises(ValueError):
            with freeze_time(fake_now, "datetime.datetime"):
                pass

    def test_freeze_time_restores_targets_after_exception(self):
        fake_now = datetime(2026, 3, 5, 21, 00, tzinfo=BERLIN)

        original_datetime = datetime

        with self.assertRaises(RuntimeError):
            with freeze_time(
                fake_now,
                "datetime.datetime",
                f"{__name__}.datetime",
            ):
                from datetime import datetime as patched_datetime

                self.assertEqual(patched_datetime.now(BERLIN), fake_now)
                self.assertEqual(datetime.now(BERLIN), fake_now)

                raise RuntimeError("Simulated test failure")

        from datetime import datetime as restored_datetime

        self.assertIs(restored_datetime, original_datetime)
        self.assertIs(datetime, original_datetime)