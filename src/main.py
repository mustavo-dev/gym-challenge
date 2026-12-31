from __future__ import annotations

import argparse
import logging
import sys

from datetime import date, datetime, timezone

from src.gymchallenge.runtime_config import (
    get_runtime_timezone,
    get_runtime_admin_name,
    load_runtime_config,
    validate_runtime_timezone,
)
from src.gymchallenge.storage_json import load_list
from src.gymchallenge.data_paths import data_path, exports_path
from src.gymchallenge.participant_ops import generate_participant_id
from src.gymchallenge.storage_ops import append_row
from src.gymchallenge.cycle_timeline import cycle_status, cycle_window_start, cycle_window_end
from src.gymchallenge.cycle_timeline import select_active_cycle
from src.gymchallenge.cycle_store import find_cycle_row
from src.gymchallenge.cycle_service import record_cycle
from src.gymchallenge.demo_data_generator import generate_demo_dataset
from src.gymchallenge.demo_data_service import persist_demo_dataset
from src.gymchallenge.dataset_reset_service import reset_dataset
from src.gymchallenge.loaders import load_memberships, load_cycles
from src.gymchallenge.submission_service import record_submission
from src.gymchallenge.correction_service import record_correction
from src.gymchallenge.lifecycle_service import reconcile_cycle_lifecycle, record_manual_lifecycle_event
from src.gymchallenge.report_service import(
    generate_cycle_report,
    render_report_csv,
)
from src.gymchallenge.membership_service import (
    MembershipEnrollmentError,
    record_membership,
)

RUNTIME_TZ = None
RUNTIME_ADMIN_NAME = None


def _cli_timezone():
    """Return the initialized or explicitly configured CLI timezone."""
    if RUNTIME_TZ is not None:
        return RUNTIME_TZ

    return get_runtime_timezone()


def _cli_admin_name():
    """Return the initialized or configured administrative identity."""
    if RUNTIME_ADMIN_NAME is not None:
        return RUNTIME_ADMIN_NAME

    return get_runtime_admin_name()


def parse_date(s: str) -> date:
    return date.fromisoformat(s)


def cmd_report(args: argparse.Namespace) -> int:
    cycle_id = args.cycle_id.strip()
    include_inactive = args.include_inactive

    result = generate_cycle_report(
        cycle_id=cycle_id,
        as_of=datetime.now(_cli_timezone()),
        tz=_cli_timezone(),
        include_inactive=include_inactive,
    )

    from_day = result.period.start_day
    to_day = result.period.end_day
    leaderboard = result.leaderboard
    display_name_map = result.display_name_map

    print(f"\nLeaderboard {from_day.isoformat()}..{to_day.isoformat()} (include_inactive={include_inactive})")

    for rank, (pid, total) in enumerate(leaderboard, start=1):
        display_name = display_name_map.get(pid, pid)
        print(f"{rank:>2}. {display_name}: {total}")

    out_name = f"leaderboard_{result.cycle_id}.csv"
    out_path = exports_path(out_name)

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        f.write(render_report_csv(result))

    print(f"\nCSV export written to: {out_path}")
    return 0

def cmd_participant_add(args: argparse.Namespace) -> int:
    first = args.first.strip()
    last = args.last.strip()

    if not first or not last:
        raise ValueError("first and last are required")

    path = data_path("participants.json")
    existing = load_list(path)

    participant_id = generate_participant_id(first=first, last=last, existing_rows=existing)

    row = {
        "participant_id": participant_id,
        "first_name": first,
        "last_name": last,
        "created_at": datetime.now(_cli_timezone()).isoformat(),
    }

    append_row(path, row)

    print(f"Added participant: {participant_id} ({last}, {first})")
    return 0

def cmd_membership_add(args: argparse.Namespace) -> int:
    cycle_id = args.cycle_id.strip()
    participant_id = args.participant_id.strip()

    try:
        row = record_membership(
            cycle_id=cycle_id,
            participant_id=participant_id,
            joined_at=datetime.now(_cli_timezone()),
            tz=_cli_timezone(),
        )

    except MembershipEnrollmentError as exc:
        if exc.code == "duplicate_membership":
            print(
                f"Membership already exists: "
                f"cycle={cycle_id} participant={participant_id}"
            )
            return 0

        raise

    print(
        f"Added membership: "
        f"cycle={row['cycle_id']} "
        f"participant={row['participant_id']}"
    )

    return 0

def cmd_submission_add(args: argparse.Namespace) -> int:
    cycle_id = args.cycle_id.strip()
    participant_id = args.participant_id.strip()
    points = int(args.points)

    tz = _cli_timezone()
    as_of = datetime.now(tz)

    if args.submitted_at:
        submitted_at = datetime.fromisoformat(args.submitted_at)
    else:
        submitted_at = as_of

    if (
        submitted_at.tzinfo is None
        or submitted_at.utcoffset() is None
    ):
        raise ValueError(
            "Submission timestamp must be timezone-aware."
        )

    if (
        submitted_at.astimezone(timezone.utc)
        > as_of.astimezone(timezone.utc)
    ):
        raise ValueError(
            "Submission timestamp cannot be in the future."
        )

    memberships = load_memberships(
        load_list(data_path("memberships.json"))
    )

    cycles = load_cycles(
        load_list(data_path("cycles.json"))
    )

    select_active_cycle(
        cycles=cycles,
        now=as_of,
        tz=tz,
    )

    try:
        row = record_submission(
            cycle_id=cycle_id,
            participant_id=participant_id,
            points=points,
            submitted_at=submitted_at,
            memberships=memberships,
            cycles=cycles,
            tz=tz,
            source="manual",
        )

    except OSError as exc:
        logging.getLogger(__name__).exception(
            "Unable to persist CLI submission."
        )
        raise ValueError(
            "Submission could not be recorded."
        ) from exc

    print(
        f"Added submission: {row['submission_id']} "
        f"participant={participant_id} points={points} "
        f"at={row['submitted_at']}"
    )

    try:
        cycle = next(
            c for c in cycles
            if c.cycle_id == cycle_id
        )

        reconcile_cycle_lifecycle(
            cycle=cycle,
            as_of=as_of,
            tz=tz,
        )

    except Exception:
        logging.getLogger(__name__).exception(
            "Submission persisted, but lifecycle reconciliation failed."
        )

        print(
            "Warning: Submission was recorded successfully, "
            "but membership status could not be updated. "
            "Do not resubmit. Lifecycle reconciliation is required.",
            file=sys.stderr,
        )

    return 0

def cmd_correction_add(args: argparse.Namespace) -> int:
    cycle_id = args.cycle_id.strip()
    participant_id = args.participant_id.strip()
    score_day = date.fromisoformat(args.score_day)
    points = int(args.points)
    reason = args.reason.strip()

    created_at = datetime.now(_cli_timezone())

    memberships = load_memberships(load_list(data_path("memberships.json")))
    cycles = load_cycles(load_list(data_path("cycles.json")))

    row = record_correction(
        cycle_id=cycle_id,
        participant_id=participant_id,
        score_day=score_day,
        new_points=points,
        reason=reason,
        created_at=created_at,
        memberships=memberships,
        cycles=cycles,
        tz=_cli_timezone(),
        admin=_cli_admin_name(),
    )

    print(f"Added correction: {row['correction_id']} participant={participant_id} day={row['score_day']} points={points}")
    return 0

def cmd_membership_reactivate(args: argparse.Namespace) -> int:
    row = record_manual_lifecycle_event(
        cycle_id=args.cycle_id.strip(),
        participant_id=args.participant_id.strip(),
        event_type="manual_reactivate",
        effective_score_day=date.fromisoformat(args.effective_day),
        reason=args.reason,
        as_of=datetime.now(_cli_timezone()),
        tz=_cli_timezone(),
        actor=_cli_admin_name(),
    )

    print(
        f"Recorded manual reactivation: "
        f"cycle={row['cycle_id']} "
        f"participant={row['participant_id']} "
        f"effective_day={row['effective_score_day']}"
    )

    return 0


def cmd_membership_deactivate(args: argparse.Namespace) -> int:
    row = record_manual_lifecycle_event(
        cycle_id=args.cycle_id.strip(),
        participant_id=args.participant_id.strip(),
        event_type="manual_inactive",
        effective_score_day=date.fromisoformat(args.effective_day),
        reason=args.reason,
        as_of=datetime.now(_cli_timezone()),
        tz=_cli_timezone(),
        actor=_cli_admin_name(),
    )

    print(
        f"Recorded manual inactivity: "
        f"cycle={row['cycle_id']} "
        f"participant={row['participant_id']} "
        f"effective_day={row['effective_score_day']}"
    )

    return 0

def cmd_system_reconcile_lifecycle(args: argparse.Namespace) -> int:
    """Reconcile lifecycle history for an active or closed cycle."""
    cycle_id = args.cycle_id.strip()

    cycles = load_cycles(load_list(data_path("cycles.json")))

    cycle = next(
        (c for c in cycles if c.cycle_id == cycle_id),
        None,
    )

    if cycle is None:
        raise ValueError("Cycle not found")

    as_of = datetime.now(_cli_timezone())

    if cycle_status(cycle, as_of, _cli_timezone()) == "planned":
        raise ValueError("Cycle has not started")

    written = reconcile_cycle_lifecycle(
        cycle=cycle,
        as_of=as_of,
        tz=_cli_timezone(),
    )

    print(
        f"Lifecycle reconciled for cycle={cycle_id}: "
        f"{len(written)} new event(s)"
    )

    return 0

def cmd_cycle_create(args: argparse.Namespace) -> int:
    row = record_cycle(
        season=args.season,
        year=args.year,
        start_day=args.start_day,
        end_day=args.end_day,
        created_at=datetime.now(_cli_timezone()),
        tz=_cli_timezone(),
    )

    print(
        f"Created cycle: {row['cycle_id']} ({row['name']}) "
        f"{row['start_day']}..{row['end_day']}"
    )

    return 0

def cmd_cycle_list(args: argparse.Namespace) -> int:
    rows = load_list(data_path("cycles.json"))

    if not rows:
        print("No cycles found.")
        return 0

    cycles = load_cycles(rows)
    now = datetime.now(_cli_timezone())

    print("Cycles:")
    for cycle in cycles:
        status = cycle_status(cycle, now, _cli_timezone())
        print(
            f"- {cycle.cycle_id} | {cycle.name} | "
            f"{cycle.start_day.isoformat()}..{cycle.end_day.isoformat()} | {status}"
        )

    return 0

def cmd_cycle_show(args: argparse.Namespace) -> int:
    cycle_id = args.cycle_id.strip()

    cycle_rows = load_list(data_path("cycles.json"))
    row = find_cycle_row(cycle_rows, cycle_id)

    if row is None:
        raise ValueError(f"cycle not found: {cycle_id}")

    cycle = load_cycles([row])[0]
    now = datetime.now(_cli_timezone())
    status = cycle_status(cycle, now, _cli_timezone())
    window_start = cycle_window_start(cycle, _cli_timezone())
    window_end = cycle_window_end(cycle, _cli_timezone())

    memberships_rows = load_list(data_path("memberships.json"))
    submissions_rows = load_list(data_path("submissions.json"))
    corrections_rows = load_list(data_path("corrections.json"))
    membership_event_rows = load_list(data_path("membership_events.json"))

    membership_count = sum(1 for r in memberships_rows if r.get("cycle_id") == cycle_id)
    submission_count = sum(1 for r in submissions_rows if r.get("cycle_id") == cycle_id)
    correction_count = sum(1 for r in corrections_rows if r.get("cycle_id") == cycle_id)
    membership_event_count = sum(1 for r in membership_event_rows if r.get("cycle_id") == cycle_id)

    print(f"Cycle: {cycle.cycle_id}")
    print(f"Name: {cycle.name}")
    print(f"Start Day: {cycle.start_day.isoformat()}")
    print(f"End Day: {cycle.end_day.isoformat()}")
    print(f"Status: {status}")
    print()
    print("Active Window:")
    print(f"  Opens:  {window_start.isoformat()}")
    print(f"  Closes: {window_end.isoformat()}")
    print()
    print("Counts:")
    print(f"  Memberships: {membership_count}")
    print(f"  Submissions: {submission_count}")
    print(f"  Corrections: {correction_count}")
    print(f"  Membership Events: {membership_event_count}")

    return 0

def cmd_system_generate_demo_data(args: argparse.Namespace) -> int:
    dataset = generate_demo_dataset(
        cycle_id=args.cycle_id,
        participant_count=args.participants,
        from_day=date.fromisoformat(args.from_day),
        to_day=date.fromisoformat(args.to_day),
        seed=args.seed,
        miss_rate=args.miss_rate,
        tz=_cli_timezone(),
    )

    destination = persist_demo_dataset(
        dataset=dataset,
        output_dir=args.output_dir,
    )

    print(f"Demo dataset written to: {destination}")

    for filename, rows in dataset.items():
        print(f"{filename}: {len(rows)}")

    return 0

def cmd_system_repair_archive_state(
    args: argparse.Namespace,
) -> int:
    from src.gymchallenge.archive_repair_service import (
        repair_archive_state,
    )

    result = repair_archive_state(
        participant_id=args.participant_id.strip(),
        event_id=args.event_id.strip(),
        confirmation=args.confirm,
        backup_dir=args.backup_dir,
        created_at=datetime.now(_cli_timezone()),
        actor=_cli_admin_name(),
    )

    if not result.changed:
        print(
            "Archive state is already consistent. "
            "No records modified."
        )
        return 0

    print("Archive state repaired successfully.")
    print(f"Participant: {result.participant_id}")
    print(f"Verified event: {result.event_id}")
    print(f"Previous archived state: {result.previous_archived}")
    print(f"Restored archived state: {result.resulting_archived}")
    print(f"Pre-repair backup preserved at: {result.backup_dir}")

    return 0

def cmd_system_reset_dataset(args: argparse.Namespace) -> int:
    backup = reset_dataset(
        confirmation=args.confirm,
        backup_dir=args.backup_dir,
        created_at=datetime.now(_cli_timezone()),
        actor=_cli_admin_name(),
    )

    print("Dataset reset successfully.")
    print(f"Pre-reset backup preserved at: {backup}")

    return 0

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gym-challenge")

    sub = parser.add_subparsers(dest="cmd", required=True)

    # system commands
    p_system = sub.add_parser("system", help="System maintenance commands")
    system_sub = p_system.add_subparsers(dest="system_cmd", required=True)

    s_reconcile = system_sub.add_parser(
        "reconcile-lifecycle",
        help="Reconcile automatic membership lifecycle transitions",
    )
    s_reconcile.add_argument("--cycle-id", required=True)
    s_reconcile.set_defaults(func=cmd_system_reconcile_lifecycle)

    s_demo = system_sub.add_parser(
        "generate-demo-data",
        help="Generate an isolated deterministic demo dataset",
    )

    s_demo.add_argument("--cycle-id", required=True)
    s_demo.add_argument("--participants", type=int, default=30)
    s_demo.add_argument("--from-day", required=True)
    s_demo.add_argument("--to-day", required=True)
    s_demo.add_argument("--seed", type=int, default=42)
    s_demo.add_argument("--miss-rate", type=float, default=0.2)
    s_demo.add_argument(
        "--output-dir",
        required=True,
        help="New isolated directory for the demonstration dataset",
    )

    s_demo.set_defaults(func=cmd_system_generate_demo_data)

    # system reset commands
    s_reset = system_sub.add_parser(
        "reset-dataset",
        help="Back up and reset local runtime data (developer only)",
    )

    s_reset.add_argument(
        "--confirm",
        required=True,
        help="Type RESET exactly to confirm",
    )

    s_reset.add_argument(
        "--backup-dir",
        required=True,
        help="New directory for the pre-reset backup",
    )

    s_reset.set_defaults(func=cmd_system_reset_dataset)

    s_repair = system_sub.add_parser(
        "repair-archive-state",
        help="Repair verified archival state (developer only)",
        description=(
            "Repair a participant's archival flag using verified "
            "historical evidence. Stop the application before use."
        ),
    )

    s_repair.add_argument(
        "--participant-id",
        required=True,
    )

    s_repair.add_argument(
        "--event-id",
        required=True,
        help="Latest verified archival event identifier",
    )

    s_repair.add_argument(
        "--confirm",
        required=True,
        help="Type REPAIR exactly to confirm",
    )

    s_repair.add_argument(
        "--backup-dir",
        required=True,
        help="New directory for the pre-repair backup",
    )

    s_repair.set_defaults(
        func=cmd_system_repair_archive_state
    )

    # cycle commands
    p_cycle = sub.add_parser("cycle", help="Manage challenge cycles")
    cycle_sub = p_cycle.add_subparsers(dest="cycle_cmd", required=True)

    c_create = cycle_sub.add_parser("create", help="Create a new cycle")
    c_create.add_argument("--season", required=True, help="spring|summer|fall|winter")
    c_create.add_argument("--year", required=True, help="YYYY")
    c_create.add_argument("--start", dest="start_day", required=True, help="YYYY-MM-DD")
    c_create.add_argument("--end", dest="end_day", required=True, help="YYYY-MM-DD")
    c_create.set_defaults(func=cmd_cycle_create)

    c_list = cycle_sub.add_parser("list", help="List cycles")
    c_list.set_defaults(func=cmd_cycle_list)

    c_show = cycle_sub.add_parser("show", help="Show detailed information for a cycle")
    c_show.add_argument("--cycle-id", required=True)
    c_show.set_defaults(func=cmd_cycle_show)

    # participant commands
    p_participant = sub.add_parser("participant", help="Manage participants")
    participant_sub = p_participant.add_subparsers(dest="participant_cmd", required=True)

    p_add = participant_sub.add_parser("add", help="Add a participant")
    p_add.add_argument("--first", required=True)
    p_add.add_argument("--last", required=True)
    p_add.set_defaults(func=cmd_participant_add)

    report = sub.add_parser("report", help="Generate leaderboard report")
    report.add_argument("--cycle-id", required=True)
    report.add_argument("--include-inactive", action="store_true")

    report.set_defaults(func=cmd_report)

    # membership commands
    p_membership = sub.add_parser("membership", help="Manage cycle memberships")
    membership_sub = p_membership.add_subparsers(dest="membership_cmd", required=True)

    m_add = membership_sub.add_parser("add", help="Add a participant to a cycle")
    m_add.add_argument("--cycle-id", required=True)
    m_add.add_argument("--participant-id", required=True)
    m_add.set_defaults(func=cmd_membership_add)

    m_reactivate = membership_sub.add_parser("reactivate", help="Reactivate a membership (reason required)")
    m_reactivate.add_argument("--cycle-id", required=True)
    m_reactivate.add_argument("--participant-id", required=True)
    m_reactivate.add_argument("--effective-day", required=True, help="YYYY-MM-DD")
    m_reactivate.add_argument("--reason", required=True)
    m_reactivate.set_defaults(func=cmd_membership_reactivate)

    m_deactivate = membership_sub.add_parser("deactivate", help="Deactivate a membership (reason required)")
    m_deactivate.add_argument("--cycle-id", required=True)
    m_deactivate.add_argument("--participant-id", required=True)
    m_deactivate.add_argument("--effective-day", required=True, help="YYYY-MM-DD")
    m_deactivate.add_argument("--reason", required=True)
    m_deactivate.set_defaults(func=cmd_membership_deactivate)

    # submission commands
    p_submission = sub.add_parser("submission", help="Manage submissions")
    submission_sub = p_submission.add_subparsers(dest="submission_cmd", required=True)

    s_add = submission_sub.add_parser("add", help="Add a submission")
    s_add.add_argument("--cycle-id", required=True)
    s_add.add_argument("--participant-id", required=True)
    s_add.add_argument("--points", required=True)
    s_add.add_argument("--submitted-at", required=False, help="ISO8601 timestamp; default now")
    s_add.set_defaults(func=cmd_submission_add)

    # correction commands
    p_correction = sub.add_parser("correction", help="Manage admin corrections")
    correction_sub = p_correction.add_subparsers(dest="correction_cmd", required=True)

    c_add = correction_sub.add_parser("add", help="Add a correction (reason required)")
    c_add.add_argument("--cycle-id", required=True)
    c_add.add_argument("--participant-id", required=True)
    c_add.add_argument("--score-day", required=True, help="YYYY-MM-DD")
    c_add.add_argument("--points", required=True)
    c_add.add_argument("--reason", required=True)
    c_add.set_defaults(func=cmd_correction_add)

    return parser


def main() -> int:
    global RUNTIME_TZ, RUNTIME_ADMIN_NAME

    parser = build_parser()
    args = parser.parse_args()

    config_values = load_runtime_config()

    runtime_tz = validate_runtime_timezone(
        config_values.get("GYM_TIMEZONE")
    )

    runtime_admin_name = config_values.get(
        "ADMIN_NAME",
        "Admin",
    )

    previous_tz = RUNTIME_TZ
    previous_admin_name = RUNTIME_ADMIN_NAME

    RUNTIME_TZ = runtime_tz
    RUNTIME_ADMIN_NAME = runtime_admin_name

    try:
        return args.func(args)
    finally:
        RUNTIME_TZ = previous_tz
        RUNTIME_ADMIN_NAME = previous_admin_name


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ValueError as exc:
        print(f"Error: {exc}")
        raise SystemExit(2)
