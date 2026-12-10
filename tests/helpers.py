from datetime import datetime
from contextlib import contextmanager, ExitStack
from unittest.mock import patch

@contextmanager
def freeze_time(fake_now: datetime, *targets: str):
    if fake_now.tzinfo is None or fake_now.utcoffset() is None:
        raise ValueError("fake_now must be timezone-aware")

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return fake_now.astimezone(tz)
            else:
                return fake_now.replace(tzinfo=None)

    with ExitStack() as stack:
        for target in targets:
            stack.enter_context(patch(target, FixedDateTime))
        yield