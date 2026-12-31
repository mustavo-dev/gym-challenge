"""Admin-facing UI routes."""

from datetime import date, datetime

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for

from src.gymchallenge.archive_timeline import ArchiveIntegrityError, validate_archive_consistency
from src.gymchallenge.correction_ops import (
    CorrectionValidationError,
    validate_correction,
)
from src.gymchallenge.scoring_time import last_completed_score_day
from src.gymchallenge.correction_service import record_correction
from src.gymchallenge.data_paths import data_path
from src.gymchallenge.id_ops import new_system_event_id
from src.gymchallenge.lifecycle_service import reconcile_cycle_lifecycle
from src.gymchallenge.loaders import load_memberships, load_cycles, load_system_events
from src.gymchallenge.participant_ops import generate_participant_id
from src.gymchallenge.report_service import generate_cycle_report, render_report_csv
from src.gymchallenge.storage_json import load_list, save_list
from src.gymchallenge.storage_ops import append_row
from src.gymchallenge.participant_store import (
    find_participant_index,
    archive_participant_row,
    restore_participant_row,
)
from src.gymchallenge.cycle_timeline import (
    CycleIntegrityError,
    cycle_status,
    select_active_cycle,
)
from src.gymchallenge.cycle_service import (
    CycleCreationError,
    get_cycle_creation_limits,
    record_cycle,
)

from src.ui.config import get_ui_timezone, get_admin_actor_name
from src.ui.services.correction_ui_service import get_corrections_for_list
from src.ui.services.cycle_ui_service import get_cycles_for_list, find_cycle_id_for_score_day
from src.ui.services.history_ui_service import get_history_for_list, filter_and_sort_history_for_view
from src.ui.services.membership_ui_service import get_memberships_for_list, filter_memberships_for_view
from src.ui.services.submission_ui_service import get_submissions_for_list, filter_and_sort_submissions_for_view
from src.ui.services.participant_admin_service import (
    get_participants_for_list,
    get_participant_choices,
    filter_participants_for_view,
    get_all_participant_choices_for_system,
)
from src.gymchallenge.membership_service import (
    MembershipEnrollmentError,
    record_membership,
)

def _reconcile_started_cycles(as_of, tz) -> None:
    """Reconcile active and closed cycles before administrative access."""
    cycles = load_cycles(
        load_list(data_path("cycles.json"))
    )

    # Reject ambiguous active-cycle authority before writing
    # any membership lifecycle changes.
    select_active_cycle(
        cycles=cycles,
        now=as_of,
        tz=tz,
    )

    for cycle in cycles:
        if cycle_status(cycle, as_of, tz) == "planned":
            continue

        reconcile_cycle_lifecycle(
            cycle=cycle,
            as_of=as_of,
            tz=tz,
        )

admin_bp = Blueprint(
    "admin",
    __name__,
)

@admin_bp.errorhandler(ArchiveIntegrityError)
@admin_bp.errorhandler(CycleIntegrityError)
def handle_data_integrity_error(exc):
    """Report dataset integrity problems to the administrator."""
    flash(str(exc), "error")
    return redirect(url_for("admin.system_page"))

@admin_bp.get("/admin")
def admin_dashboard():
    """Render the admin dashboard."""
    return render_template(
        "admin/dashboard.html",
        page_title="Admin Dashboard",
    )


@admin_bp.route("/admin/participants", methods=["GET", "POST"])
def participants_page():
    if request.method == "POST":
        first = request.form.get("first_name", "").strip()
        last = request.form.get("last_name", "").strip()

        if not first or not last:
            flash("First name and last name are required.", "error")
            return redirect(url_for("admin.participants_page"))

        ui_tz = get_ui_timezone()

        path = data_path("participants.json")
        existing = load_list(path)

        participant_id = generate_participant_id(
            first=first,
            last=last,
            existing_rows=existing,
        )

        row = {
            "participant_id": participant_id,
            "first_name": first,
            "last_name": last,
            "created_at": datetime.now(ui_tz).isoformat(),
            "archived": False,
        }

        append_row(path, row)

        flash(f"Added participant: {participant_id}", "success")
        return redirect(url_for("admin.participants_page"))

    search_value = request.args.get("search", "").strip()

    participants = get_participants_for_list()
    participants = filter_participants_for_view(participants, search_value)

    return render_template(
        "admin/participants.html",
        page_title="Participants",
        participants=participants,
        search_value=search_value,
        total=len(participants),
    )


@admin_bp.route("/admin/memberships", methods=["GET", "POST"])
def memberships_page():
    """Render and process administrative cycle memberships."""

    ui_tz = get_ui_timezone()
    now = datetime.now(ui_tz)

    if request.method == "POST":
        cycle_id = request.form.get("cycle_id", "").strip()
        participant_id = request.form.get("participant_id", "").strip()

        try:
            record_membership(
                cycle_id=cycle_id,
                participant_id=participant_id,
                joined_at=now,
                tz=ui_tz,
            )

        except MembershipEnrollmentError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.memberships_page"))

        flash("Member successfully added to cycle.", "success")
        return redirect(url_for("admin.memberships_page"))

    membership_filter = request.args.get(
        "membership_filter",
        "all",
    ).strip()

    _reconcile_started_cycles(
        as_of=now,
        tz=ui_tz,
    )

    memberships = get_memberships_for_list()

    memberships = filter_memberships_for_view(
        memberships,
        membership_filter,
    )

    participant_choices = get_participant_choices()

    cycle_choices = get_cycles_for_list()

    enrollment_cycle_choices = [
        cycle
        for cycle in cycle_choices
        if cycle["status_label"] in {"Planned", "Active"}
    ]

    return render_template(
        "admin/memberships.html",
        page_title="Memberships",
        memberships=memberships,
        participant_choices=participant_choices,
        cycle_choices=cycle_choices,
        enrollment_cycle_choices=enrollment_cycle_choices,
        membership_filter=membership_filter,
    )


@admin_bp.get("/admin/submissions")
def submissions_page():
    """Render the admin submissions page."""
    participant_id = request.args.get("participant_id", "").strip()
    points_value = request.args.get("points", "").strip()
    sort_value = request.args.get("sort", "newest").strip()

    submissions = get_submissions_for_list()
    submissions = filter_and_sort_submissions_for_view(
        submissions=submissions,
        participant_id=participant_id,
        points_value=points_value,
        sort_value=sort_value,
    )

    participant_choices = get_participant_choices()

    return render_template(
        "admin/submissions.html",
        page_title="Submissions",
        submissions=submissions,
        participant_choices=participant_choices,
        participant_id=participant_id,
        points_value=points_value,
        sort_value=sort_value,
        total=len(submissions),
    )


@admin_bp.route("/admin/corrections", methods=["GET", "POST"])
def corrections_page():
    if request.method == "POST":
        participant_id = request.form.get("participant_id", "").strip()
        score_day = request.form.get("score_day", "").strip()
        new_points_raw = request.form.get("new_points", "").strip()
        reason = request.form.get("reason", "").strip()

        if not (participant_id and score_day and new_points_raw and reason):
            flash("All correction fields are required.", "error")
            return redirect(url_for("admin.corrections_page"))

        ui_tz = get_ui_timezone()

        try:
            new_points = int(new_points_raw)
        except ValueError:
            flash("Points must be a number.", "error")
            return redirect(url_for("admin.corrections_page"))

        try:
            score_day_date = date.fromisoformat(score_day)
        except ValueError:
            flash("Score day must be a valid date.", "error")
            return redirect(url_for("admin.corrections_page"))

        cycle_id = find_cycle_id_for_score_day(score_day_date)
        if cycle_id is None:
            flash("No matching cycle found for that score day.", "error")
            return redirect(url_for("admin.corrections_page"))

        memberships = load_memberships(load_list(data_path("memberships.json")))
        cycles = load_cycles(load_list(data_path("cycles.json")))

        created_at = datetime.now(ui_tz)

        try:
            record_correction(
                cycle_id=cycle_id,
                participant_id=participant_id,
                score_day=score_day_date,
                new_points=new_points,
                reason=reason,
                created_at=created_at,
                memberships=memberships,
                cycles=cycles,
                tz=ui_tz,
                admin=get_admin_actor_name(),
            )
        except CorrectionValidationError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.corrections_page"))

        flash("Correction added for participant.", "success")
        return redirect(url_for("admin.corrections_page"))

    corrections = get_corrections_for_list()

    score_day_value = request.args.get("score_day", "").strip()
    participant_choices = []
    correction_message = ""

    if not score_day_value:
        correction_message = (
            "Select a score day and load eligible participants."
        )
    else:
        try:
            score_day_date = date.fromisoformat(score_day_value)
        except ValueError:
            correction_message = "Score day must be a valid date."
        else:
            ui_tz = get_ui_timezone()
            now = datetime.now(ui_tz)

            cycles = load_cycles(
                load_list(data_path("cycles.json"))
            )

            matching_cycles = [
                cycle
                for cycle in cycles
                if cycle.start_day <= score_day_date <= cycle.end_day
            ]

            if not matching_cycles:
                correction_message = (
                    "No cycle contains the selected score day."
                )

            elif len(matching_cycles) > 1:
                correction_message = (
                    "Multiple cycles contain the selected score day. "
                    "Resolve the overlapping cycles before continuing."
                )

            elif score_day_date > last_completed_score_day(
                as_of=now,
                tz=ui_tz,
            ):
                correction_message = (
                    "Corrections may only be applied to completed score days."
                )

            else:
                cycle = matching_cycles[0]

                memberships = load_memberships(
                    load_list(data_path("memberships.json"))
                )

                for choice in get_participant_choices():
                    # Evaluate target eligibility with the same validator
                    # used by the correction persistence service.
                    # These placeholder points and reason are never saved.
                    try:
                        validate_correction(
                            cycle_id=cycle.cycle_id,
                            participant_id=choice["participant_id"],
                            score_day=score_day_date,
                            new_points=0,
                            reason="Eligibility evaluation",
                            created_at=now,
                            memberships=memberships,
                            cycles=cycles,
                            tz=ui_tz,
                        )
                    except CorrectionValidationError:
                        continue

                    participant_choices.append(choice)

                if not participant_choices:
                    correction_message = (
                        "No eligible participants for the selected score day."
                    )

    correction_enabled = bool(participant_choices)

    return render_template(
        "admin/corrections.html",
        page_title="Corrections",
        corrections=corrections,
        participant_choices=participant_choices,
        total=len(corrections),
        score_day_value=score_day_value,
        correction_enabled=correction_enabled,
        correction_message=correction_message,
    )


@admin_bp.route("/admin/cycles", methods=["GET", "POST"])
def cycles_page():
    """Render and process administrative cycle creation."""

    ui_tz = get_ui_timezone()
    now = datetime.now(ui_tz)

    if request.method == "POST":
        try:
            row = record_cycle(
                season=request.form.get("season", ""),
                year=request.form.get("year", ""),
                start_day=request.form.get("start_day", ""),
                end_day=request.form.get("end_day", ""),
                created_at=now,
                tz=ui_tz,
            )

        except CycleCreationError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.cycles_page"))

        flash(
            f"Created cycle: {row['cycle_id']}",
            "success",
        )

        return redirect(url_for("admin.cycles_page"))

    cycles = get_cycles_for_list()

    creation_limits = get_cycle_creation_limits(
        now=now,
        tz=ui_tz,
    )

    return render_template(
        "admin/cycles.html",
        page_title="Cycles",
        cycles=cycles,
        **creation_limits,
    )

@admin_bp.route("/admin/reports", methods=["GET", "POST"])
def reports_page():
    """Render and process the admin reports page."""
    cycle_choices = get_cycles_for_list()

    if request.method == "POST":
        cycle_id = request.form.get("cycle_id", "").strip()
        report_type = request.form.get("report_type", "").strip()
        include_inactive = request.form.get("include_inactive") == "1"

        if not cycle_id:
            flash("Cycle is required.", "error")
            return redirect(url_for("admin.reports_page"))

        if report_type != "leaderboard":
            flash("Unsupported report type.", "error")
            return redirect(url_for("admin.reports_page"))

        ui_tz = get_ui_timezone()

        try:
            result = generate_cycle_report(
                cycle_id=cycle_id,
                as_of=datetime.now(ui_tz),
                tz=ui_tz,
                include_inactive=include_inactive,
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("admin.reports_page"))

        csv_data = render_report_csv(result)

        filename = f"leaderboard_{result.cycle_id}.csv"

        return Response(
            csv_data,
            mimetype="text/csv",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            },
        )

    return render_template(
        "admin/reports.html",
        page_title="Reports",
        cycle_choices=cycle_choices,
    )

@admin_bp.route("/admin/system", methods=["GET", "POST"])
def system_page():
    """Render and process the admin system page."""

    if request.method == "POST":
        action = request.form.get("action", "").strip()

        if action not in {"archive", "restore"}:
            flash("Unsupported system action.", "error")
            return redirect(url_for("admin.system_page"))

        participant_id = request.form.get("participant_id", "").strip()
        confirm_archive = request.form.get("confirm_archive", "").strip()

        if not participant_id:
            flash("Participant selection is required.", "error")
            return redirect(url_for("admin.system_page"))

        if action == "archive" and confirm_archive != "yes":
            flash("Archive cancelled. Confirmation was not accepted.", "error")
            return redirect(url_for("admin.system_page"))

        participant_rows = load_list(data_path("participants.json"))

        index = find_participant_index(
            participant_rows,
            participant_id,
        )

        if index is None:
            flash("Participant was not found.", "error")
            return redirect(url_for("admin.system_page"))

        system_events = load_system_events(
            load_list(data_path("system_events.json"))
        )

        validate_archive_consistency(
            participant_rows=participant_rows,
            events=system_events,
            participant_ids=[participant_id],
        )

        if action == "archive":
            changed = archive_participant_row(
                participant_rows,
                participant_id,
            )

            if not changed:
                flash("Participant is already archived.", "error")
                return redirect(url_for("admin.system_page"))

            event_type = "participant_archived"
            reason = "archived via system page"
            success_message = "Participant archived successfully."

        else:
            changed = restore_participant_row(
                participant_rows,
                participant_id,
            )

            if not changed:
                flash("Participant is already restored.", "error")
                return redirect(url_for("admin.system_page"))

            event_type = "participant_restored"
            reason = "restored via system page"
            success_message = "Participant restored successfully."

        append_row(
            data_path("system_events.json"),
            {
                "event_id": new_system_event_id(),
                "event_type": event_type,
                "participant_id": participant_id,
                "reason": reason,
                "created_at": datetime.now(get_ui_timezone()).isoformat(),
                "actor": get_admin_actor_name(),
            },
        )

        save_list(
            data_path("participants.json"),
            participant_rows,
        )

        flash(success_message, "success")
        return redirect(url_for("admin.system_page"))

    participant_choices = get_all_participant_choices_for_system()

    return render_template(
        "admin/system.html",
        page_title="System",
        participant_choices=participant_choices,
    )

@admin_bp.get("/admin/history")
def history_page():
    """Render the admin history page."""

    entry_type = request.args.get(
        "entry_type",
        "all",
    ).strip()

    participant_id = request.args.get(
        "participant_id",
        "",
    ).strip()

    sort_value = request.args.get(
        "sort",
        "newest",
    ).strip()

    history_entries = get_history_for_list()

    history_entries = filter_and_sort_history_for_view(
        history_entries=history_entries,
        entry_type=entry_type,
        participant_id=participant_id,
        sort_value=sort_value,
    )

    participant_choices = get_all_participant_choices_for_system()

    return render_template(
        "admin/history.html",
        page_title="History",
        history_entries=history_entries,
        participant_choices=participant_choices,
        entry_type=entry_type,
        participant_id=participant_id,
        sort_value=sort_value,
        total=len(history_entries),
    )
