from datetime import date
from zoneinfo import ZoneInfo
from .models import Submission
from .scoring_time import score_day_for_timestamp

def has_duplicate_submission(
        submissions: list[Submission],
        cycle_id: str,
        participant_id: str,
        score_day: date,
        tz: ZoneInfo,
) -> bool:
    for submission in submissions:
        if (submission.cycle_id == cycle_id
           and submission.participant_id == participant_id
           and score_day_for_timestamp(dt=submission.submitted_at, tz=tz) == score_day
        ):
            return True
    return False
