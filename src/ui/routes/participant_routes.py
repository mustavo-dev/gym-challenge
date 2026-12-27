"""Participant-facing UI routes."""
from flask import Blueprint, render_template, request, redirect, url_for, flash

from src.gymchallenge.lifecycle_service import reconcile_cycle_lifecycle
from src.ui.config import get_ui_timezone
from src.ui.services.submit_ui_service import get_submit_page_context

def _run_auto_inactive_and_reactivate(active_cycle, ui_tz, as_of) -> None:
    """Reconcile and persist lifecycle changes for the selected cycle."""
    reconcile_cycle_lifecycle(
        cycle=active_cycle,
        as_of=as_of,
        tz=ui_tz,
    )

participant_bp = Blueprint(
    "participant",
    __name__,
)

SUBMISSION_ERROR_MESSAGES = {
    "invalid_points": "Daily score must be between -3 and 5.",
    "membership_not_found": "Selected participant is not eligible to submit for the active cycle.",
    "membership_ineligible": "Selected participant is not eligible to submit for the active cycle.",
    "outside_scoring_window": "Submissions are only accepted during the active scoring window.",
    "cycle_not_found": "No active cycle is currently accepting submissions.",
    "outside_cycle_range": "No active cycle is currently accepting submissions.",
    "duplicate_submission": "A submission for this participant has already been recorded for the current score day.",
}

@participant_bp.route("/submit", methods=["GET", "POST"])
def submit_page():
    from datetime import datetime
    from src.gymchallenge.submission_ops import SubmissionValidationError
    from src.gymchallenge.submission_service import record_submission

    ui_tz = get_ui_timezone()
    now = datetime.now(ui_tz)

    context = get_submit_page_context(now=now)

    if request.method == "GET" and context["active_cycle"] is not None:
        _run_auto_inactive_and_reactivate(
            active_cycle=context["active_cycle"],
            ui_tz=ui_tz,
            as_of=now,
        )

    if request.method == "POST":
        if not context["submit_enabled"] or context["active_cycle"] is None:
            flash("No active cycle is currently accepting submissions.", "error")
            return redirect(url_for(".submit_page"))

        participant_id = request.form.get("participant_id", "").strip()
        points_raw = request.form.get("points", "").strip()

        if not participant_id or not points_raw:
            flash("Participant and daily score are required.", "error")
            return redirect(url_for(".submit_page"))

        valid_participant_ids = {
            row["participant_id"] for row in context["participant_choices"]
        }
        if participant_id not in valid_participant_ids:
            flash("Selected participant is not eligible to submit for the active cycle.", "error")
            return redirect(url_for(".submit_page"))

        try:
            points = int(points_raw)
        except ValueError:
            flash("Daily score must be a valid number.", "error")
            return redirect(url_for(".submit_page"))

        active_cycle = context["active_cycle"]

        try:
            record_submission(
                cycle_id=active_cycle.cycle_id,
                participant_id=participant_id,
                points=points,
                submitted_at=now,
                memberships=context["memberships"],
                cycles=context["cycles"],
                tz=ui_tz,
                source="ui",
            )
        except SubmissionValidationError as exc:
            flash(
                SUBMISSION_ERROR_MESSAGES.get(exc.code, str(exc)),
                "error",
            )
            return redirect(url_for(".submit_page"))

        _run_auto_inactive_and_reactivate(
            active_cycle=active_cycle,
            ui_tz=ui_tz,
            as_of=now
        )


        recorded_display = now.strftime("%Y-%m-%d %H:%M %Z")
        flash(
            f"Score submitted successfully. Recorded at: {recorded_display}",
            "success",
        )
        return redirect(url_for(".submit_page", success="1"))

    auto_reset_success = request.args.get("success") == "1"

    return render_template(
        "participant/submit.html",
        active_cycle=context["active_cycle"],
        participant_choices=context["participant_choices"],
        submit_enabled=context["submit_enabled"],
        submit_message=context["submit_message"],
        auto_reset_success=auto_reset_success,
    )
