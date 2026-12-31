#!/usr/bin/env bash
# Run from the Gym Challenge repository root.
set -euo pipefail
umask 077

REPO="$PWD"
PY="$REPO/.venv/bin/python"
test -x "$PY"
test -f src/ui/app.py
./scripts/run.sh test

VERIFY_ROOT="$(mktemp -d)"
trap 'rm -rf -- "$VERIFY_ROOT"' EXIT
cp -a src "$VERIFY_ROOT/"
cd "$VERIFY_ROOT"
mkdir -p instance data exports
unset SECRET_KEY PYTHONPATH PYTHONHOME

"$PY" - <<'PY'
import csv
import io
import json
import secrets
import sys
from contextlib import ExitStack
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from flask import template_rendered

ROOT = Path.cwd().resolve()
DATA = ROOT / "data"
TZ = ZoneInfo("Europe/Berlin")
START = date(2027, 1, 3)
END = date(2027, 1, 16)
CYCLE = "winter27"
FILES = (
    "cycles.json", "participants.json", "memberships.json",
    "submissions.json", "corrections.json", "membership_events.json",
    "system_events.json",
)

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def passed(message):
    print(f"[PASS] {message}", flush=True)

for filename in FILES:
    (DATA / filename).write_text("[]\n", encoding="utf-8")

config = {
    "CHALLENGE_NAME": "v1.3 Acceptance Rehearsal",
    "GYM_NAME": "Synthetic Verification Gym",
    "ADMIN_NAME": "Verification Admin",
    "GYM_TIMEZONE": "Europe/Berlin",
    "SECRET_KEY": secrets.token_hex(32),
}
(ROOT / "instance" / "config.py").write_text(
    "".join(f"{key} = {value!r}\n" for key, value in config.items()),
    encoding="utf-8",
)
from src.ui.app import create_app
from src.gymchallenge.data_paths import data_dir
require(Path(data_dir()).resolve() == DATA, "Data directory is not isolated.")
app = create_app(instance_path=str(ROOT / "instance"))
app.config["TESTING"] = True
client = app.test_client()
passed("Isolated runtime configuration established")

clock = datetime(2027, 1, 3, 10, 0, tzinfo=TZ)

class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return clock.replace(tzinfo=None) if tz is None else clock.astimezone(tz)

def set_clock(day, hour, minute=0):
    global clock
    clock = datetime(day.year, day.month, day.day, hour, minute, tzinfo=TZ)

def score_day(number):
    return START + timedelta(days=number - 1)

def rows(filename):
    return json.loads((DATA / filename).read_text(encoding="utf-8"))

def snapshot():
    return {name: (DATA / name).read_bytes() for name in FILES}

def get_page(path):
    response = client.get(path)
    require(response.status_code == 200, f"GET {path}: HTTP {response.status_code}")
    return response

def get_context(path):
    rendered = []
    def capture(sender, template, context, **extra):
        rendered.append(context)
    with template_rendered.connected_to(capture, app):
        get_page(path)
    require(bool(rendered), f"No template rendered for {path}")
    return rendered[-1]

def post(path, payload, accepted=True):
    before = snapshot()
    response = client.post(path, data=payload, follow_redirects=False)
    require(response.status_code in {302, 303},
            f"POST {path}: HTTP {response.status_code}")
    with client.session_transaction() as session:
        flashes = list(session.get("_flashes", []))
    expected_category = "success" if accepted else "error"
    require(any(category == expected_category for category, _ in flashes),
            f"POST {path}: unexpected messages {flashes}")
    get_page(response.headers["Location"])
    if not accepted:
        require(before == snapshot(), f"Rejected operation modified records: {path}")

NAMES = {
    "P1": ("Jordan A.", "Reed"), "P2": ("Jordan B.", "Reed"),
    "P3": ("Casey", "Morgan"), "P4": ("Riley", "Shaw"),
    "P5": ("Taylor", "Quinn"), "P6": ("Avery", "Lane"),
}
IDS = {}

def submit(code, points, accepted=True):
    before = len(rows("submissions.json"))
    post("/submit", {"participant_id": IDS[code], "points": str(points)}, accepted)
    submissions = rows("submissions.json")
    require(len(submissions) == before + int(accepted),
            f"Unexpected submission count for {code}")
    if accepted:
        actual = submissions[-1]
        require(actual["participant_id"] == IDS[code]
                and actual["cycle_id"] == CYCLE
                and actual["points"] == points and actual["source"] == "ui",
                f"Incorrect persisted submission: {code}")

def correct(code, day, points, accepted=True):
    before = len(rows("corrections.json"))
    post("/admin/corrections", {
        "participant_id": IDS[code], "score_day": day.isoformat(),
        "new_points": str(points), "reason": "Acceptance rehearsal",
    }, accepted)
    corrections = rows("corrections.json")
    require(len(corrections) == before + int(accepted),
            f"Unexpected correction count for {code}")
    if accepted:
        actual = corrections[-1]
        require(actual["participant_id"] == IDS[code]
                and actual["score_day"] == day.isoformat()
                and actual["new_points"] == points,
                f"Incorrect persisted correction: {code}")

def archive_or_restore(code, action):
    post("/admin/system", {
        "action": action, "participant_id": IDS[code], "confirm_archive": "yes",
    })
    participant = next(row for row in rows("participants.json")
                       if row["participant_id"] == IDS[code])
    require(participant["archived"] == (action == "archive"),
            f"Incorrect archive state for {code}")

def membership(code):
    return next(row for row in rows("memberships.json")
                if row["participant_id"] == IDS[code] and row["cycle_id"] == CYCLE)

def report(include_inactive):
    response = client.post("/admin/reports", data={
        "cycle_id": CYCLE, "report_type": "leaderboard",
        "include_inactive": "1" if include_inactive else "0",
    })
    require(response.status_code == 200, f"Leaderboard failed: HTTP {response.status_code}")
    require(response.mimetype == "text/csv", "Leaderboard response is not CSV.")
    reader = csv.DictReader(io.StringIO(response.get_data(as_text=True)))
    require(reader.fieldnames == ["Rank", "Participant ID", "Display Name", "Total Points"],
            f"Incorrect CSV fields: {reader.fieldnames}")
    result, scores = {}, []
    for row in reader:
        pid = row["Participant ID"]
        require(pid not in result, f"Duplicate leaderboard participant: {pid}")
        points = int(row["Total Points"])
        result[pid] = points
        scores.append(points)
    require(scores == sorted(scores, reverse=True), "Leaderboard is not sorted.")
    return result

def verify_report(expected, include_inactive):
    expected_ids = {IDS[code]: points for code, points in expected.items()
                    if points is not None}
    actual = report(include_inactive)
    require(actual == expected_ids,
            f"Leaderboard mismatch at {clock.isoformat()}\n"
            f"Include inactive: {include_inactive}\n"
            f"Expected: {expected_ids}\nActual: {actual}")

# Fixed independent expectations; never derived from program output.
EXPECTED_TOTALS = {
    "P1": [3,6,9,12,15,18,21,24,27,30,33,36,39,42],
    "P2": [1,2,6,7,8,9,10,11,12,13,14,15,16,17],
    "P3": [2,4,6,8,5,2,None,None,-1,-4,-2,0,2,4],
    "P4": [-3,-6,-9,-12,-15,-18,-21,-24,-27,-30,-33,-36,-39,-42],
    "P5": [-3,-6,-9,-12,-10,-6,-9,-12,-15,-18,-13,-11,-14,-17],
}
EXPECTED_INACTIVE_DAYS = {4, 5, 10}
P3_SUBMISSION_DAYS = {1, 2, 3, 4, 11, 12, 13, 14}
P5_SUBMISSIONS = {6: 4, 11: 5, 12: 2}

with ExitStack() as stack:
    for name, module in list(sys.modules.items()):
        if name.startswith("src.") and getattr(module, "datetime", None) is datetime:
            stack.enter_context(patch.object(module, "datetime", FrozenDateTime))
    stack.enter_context(patch("datetime.datetime", FrozenDateTime))

    post("/admin/cycles", {
        "season": "winter", "year": "2027",
        "start_day": START.isoformat(), "end_day": END.isoformat(),
    })
    require(len(rows("cycles.json")) == 1 and rows("cycles.json")[0]["cycle_id"] == CYCLE,
            "Incorrect cycle created.")
    for code, (first, last) in NAMES.items():
        post("/admin/participants", {"first_name": first, "last_name": last})
        participant = next(row for row in rows("participants.json")
                           if row["first_name"] == first and row["last_name"] == last)
        IDS[code] = participant["participant_id"]
    require(len(set(IDS.values())) == 6, "Participant IDs are not unique.")
    post("/admin/participants", {"first_name": "Jordan A.", "last_name": "Reed"}, False)
    for code in ("P1", "P2", "P3", "P4", "P5"):
        post("/admin/memberships", {"cycle_id": CYCLE, "participant_id": IDS[code]})
    post("/admin/memberships", {"cycle_id": CYCLE, "participant_id": IDS["P1"]}, False)
    require(not rows("membership_events.json"), "Premature membership events.")
    require(get_context("/submit")["submit_enabled"] is False, "Planned cycle permits submissions.")
    submit("P1", 3, False)
    post("/admin/reports", {"cycle_id": CYCLE, "report_type": "leaderboard",
                            "include_inactive": "1"}, False)
    passed("Planned cycle and six participants established")
    passed("Duplicate participant and enrollment rejected")
    passed("Five memberships established without premature events")
    passed("Planned cycle cannot accept scores or generate reports")

    for number in range(1, 15):
        day = score_day(number)
        closing_day = day + timedelta(days=1)
        print(f"\n=== DAY {number}: {day.isoformat()} ===", flush=True)
        set_clock(day, 19, 59)
        require(not get_context("/submit")["submit_enabled"], f"Day {number}: window opened early.")
        set_clock(day, 20, 0)
        context = get_context("/submit")
        require(context["submit_enabled"], f"Day {number}: scoring window failed to open.")
        choices = {row["participant_id"] for row in context["participant_choices"]}
        eligible = {IDS[code] for code in ("P1", "P2", "P3", "P4", "P5")
                    if not (code == "P3" and number in {7, 8})}
        require(choices == eligible, f"Day {number}: incorrect participant choices.")
        if number == 1:
            submit("P6", 5, False)
        submit("P1", 3)
        if number == 1:
            submit("P1", 3, False)
        submit("P2", 1)
        if number in P3_SUBMISSION_DAYS:
            submit("P3", 2)
        if number == 7:
            submit("P3", 2, False)
            correct("P3", score_day(6), 5, False)
        if number == 2:
            set_clock(closing_day, 9, 0)
        submit("P4", -3)
        if number in P5_SUBMISSIONS:
            submit("P5", P5_SUBMISSIONS[number])
            require(membership("P5")["active_in_cycle"], f"Day {number}: P5 failed to reactivate.")
        if number == 1:
            verify_report({"P1": 3, "P2": 1, "P3": 2, "P4": -3, "P5": 0}, True)
            passed("Open score day has no premature penalty")
        if number == 3:
            correct("P2", day, 5, False)
            passed("Open-day correction rejected")
        set_clock(closing_day, 11, 59)
        require(get_context("/submit")["submit_enabled"], f"Day {number}: window closed early.")
        set_clock(closing_day, 12, 0)
        require(not get_context("/submit")["submit_enabled"], f"Day {number}: window failed to close.")
        get_page("/admin/memberships")
        if number == 2:
            submit("P1", 3, False)
        if number == 3:
            require(report(True)[IDS["P2"]] == 3, "Incorrect P2 score before correction.")
            for invalid in (-4, 6, "1.5"):
                correct("P2", day, invalid, False)
            correct("P2", day, 5)
            require(report(True)[IDS["P2"]] == 7, "Incorrect score after first correction.")
            set_clock(closing_day, 12, 1)
            correct("P2", day, 4)
            require(report(True)[IDS["P2"]] == 6, "Incorrect replacement correction score.")
            passed("Correction bounds and precedence verified")
        if number == 5:
            require(report(True)[IDS["P5"]] == -12, "Uncorrected inactive day incurred a penalty.")
            events_before = rows("membership_events.json")
            correct("P5", day, 2)
            require(not membership("P5")["active_in_cycle"], "Correction reactivated member.")
            require(rows("membership_events.json") == events_before, "Correction created lifecycle event.")
            passed("Inactive-day correction counts without reactivation")
        expected = {code: totals[number - 1] for code, totals in EXPECTED_TOTALS.items()}
        verify_report(expected, True)
        default_expected = dict(expected)
        if number in EXPECTED_INACTIVE_DAYS:
            default_expected["P5"] = None
        verify_report(default_expected, False)
        require(membership("P5")["active_in_cycle"] == (number not in EXPECTED_INACTIVE_DAYS),
                f"Day {number}: incorrect P5 lifecycle state.")
        require(membership("P4")["active_in_cycle"], f"Day {number}: negative scores caused inactivity.")
        if number not in {7, 8}:
            require(membership("P3")["active_in_cycle"], f"Day {number}: incorrect P3 state.")
        before = snapshot()
        get_page("/admin/memberships")
        get_page("/submit")
        require(snapshot() == before, f"Day {number}: repeated reconciliation modified records.")
        passed("Default leaderboard matches independent expectations")
        passed("Inactive-inclusive leaderboard matches expectations")
        passed("Membership state and reconciliation verified")
        print("Verified totals:", expected)
        if number == 6:
            set_clock(closing_day, 12, 15)
            archive_or_restore("P3", "archive")
            require(IDS["P3"] not in report(True), "Archived participant remains in active report.")
            passed("P3 archived after Day 6 checkpoint")
        if number == 8:
            set_clock(closing_day, 12, 15)
            archive_or_restore("P3", "restore")
            require(report(True)[IDS["P3"]] == 2, "Restored participant lost historical points.")
            passed("P3 restored without historical point loss")

    for filename, count in (
        ("cycles.json", 1), ("participants.json", 6), ("memberships.json", 5),
        ("submissions.json", 53), ("corrections.json", 3),
    ):
        require(len(rows(filename)) == count, f"Incorrect final record count: {filename}")

    actual_events = [(row["participant_id"], row["event_type"], row["effective_score_day"])
                     for row in rows("membership_events.json")]
    # Canonical persisted event identifiers, not human-readable labels.
    expected_events = [
        (IDS["P5"], "auto_inactive", score_day(5).isoformat()),
        (IDS["P5"], "auto_reactivate_submission", score_day(6).isoformat()),
        (IDS["P5"], "auto_inactive", score_day(11).isoformat()),
        (IDS["P5"], "auto_reactivate_submission", score_day(11).isoformat()),
    ]
    require(actual_events == expected_events,
            f"Incorrect final automatic lifecycle history.\n"
            f"Expected: {expected_events}\nActual: {actual_events}")
    require([(row["participant_id"], row["event_type"]) for row in rows("system_events.json")]
            == [(IDS["P3"], "participant_archived"), (IDS["P3"], "participant_restored")],
            "Incorrect archival history.")
    final_expected = {"P1": 42, "P2": 17, "P3": 4, "P4": -42, "P5": -17}
    verify_report(final_expected, True)
    verify_report(final_expected, False)
    submit("P1", 3, False)
    passed("Final record counts match acceptance plan")
    passed("Both inactivity/reactivation sequences verified")
    passed("Final scoring window rejects submissions")

    historical_default = report(False)
    historical_inclusive = report(True)
    preserved_files = {filename: (DATA / filename).read_bytes()
                       for filename in ("cycles.json", "memberships.json", "submissions.json",
                                        "corrections.json", "membership_events.json")}
    set_clock(END + timedelta(days=1), 12, 15)
    archive_or_restore("P1", "archive")
    require(report(False) == historical_default and report(True) == historical_inclusive,
            "Archival changed a completed-cycle report.")
    set_clock(END + timedelta(days=1), 12, 16)
    archive_or_restore("P1", "restore")
    require(report(False) == historical_default and report(True) == historical_inclusive,
            "Restoration changed a completed-cycle report.")
    require(all((DATA / filename).read_bytes() == original
                for filename, original in preserved_files.items()),
            "Historical scoring or membership records changed.")
    passed("Completed-cycle results survive archival and restoration")
    require(len(rows("system_events.json")) == 4, "Incorrect final system history.")
    for filename in FILES:
        require(isinstance(rows(filename), list), f"Invalid runtime JSON: {filename}")
    require(not list(DATA.glob("*.tmp")), "Unresolved temporary storage files.")
    passed("All runtime records remain readable")

    print("\n========================================")
    print("AUD-003 ACCEPTANCE REHEARSAL PASSED")
    print("========================================")
    print("Score days verified:          14")
    print("Daily leaderboards verified:  28")
    print("Participants:                  6")
    print("Memberships:                   5")
    print("Valid submissions:            53")
    print("Valid corrections:             3")
    print("Automatic inactivity events:   2")
    print("Automatic reactivation events: 2")
    print("Final historical integrity: PASS")
    print("----------------------------------------")
    for code, points in sorted(final_expected.items(), key=lambda item: item[1], reverse=True):
        first, last = NAMES[code]
        print(f"{last}, {first}: {points:+d}")
    print("========================================")
PY

cd "$REPO"
git --no-pager diff --check
git status --short --branch
