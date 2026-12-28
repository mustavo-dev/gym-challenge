# Gym Challenge UI Runbook

This document explains how to configure, run, and validate the gym-challenge UI locally.

The UI is now **config-driven** for customer-specific values.
Do not hardcode customer identity or timezone into runtime code.

For the full configuration model and release process, see:

docs/configuration-and-release.md

Purpose
Use this runbook when:

preparing a local QA instance
validating a repaired build
smoke testing UI behavior
preparing a customer-specific local instance before hosted deployment

Prerequisites
From the repository root:
Activate the virtual environment:
source .venv/bin/activate

Required Local Configuration
Create this file before running the UI:
instance/config.py

Example template:
CHALLENGE_NAME = "Spring Nutrition Challenge"
GYM_NAME = "Example Gym"
ADMIN_NAME = "Example Admin"
GYM_TIMEZONE = "America/New_York"
SECRET_KEY = "replace-with-a-long-random-secret"

Notes:
CHALLENGE_NAME controls challenge identity in the UI
GYM_NAME controls gym identity shown in admin views
ADMIN_NAME controls admin-facing identity and persisted admin metadata
GYM_TIMEZONE controls scoring window logic, score-day calculation, report elapsed-day cutoff logic, and runtime timestamps
SECRET_KEY is required for proper Flask session/flash behavior

For hosted deployment later, environment-provided SECRET_KEY is preferred.

Start the UI
Run:
python3 run_ui.py

Expected local address:
http://127.0.0.1:5000

Start the CLI
Run:
python3 -m src.main --help

Use the CLI for direct data operations, setup tasks, and validation support.

UI Entry Points
Participant page
/submit

Use this page for participant daily score submission.

Admin dashboard
/admin

Use this page for admin navigation and access to system operations.

Admin Sections
Current admin pages:
/admin
/admin/participants
/admin/memberships
/admin/submissions
/admin/corrections
/admin/cycles
/admin/reports
/admin/system
/admin/history

Current Runtime Behavior Notes
Config-driven identity

The UI now reads challenge, gym, admin, and timezone values from config.

Customer-specific rollout should be performed through instance/config.py, not by editing route or template code.

Configured timezone behavior

The gym timezone is now configured through:
GYM_TIMEZONE = "America/New_York"

The configured timezone affects:
submission window evaluation
score-day calculation
elapsed-day cutoff for active-cycle reports
displayed submission timestamps
runtime-generated timestamps in the UI layer
Submit success feedback

The submit page now shows a human-readable recorded timestamp after successful submission.

Admin submissions visibility
The admin submissions page now exposes score day and uses improved timestamp sorting.

Corrections flow

Administrative corrections are intended for exceptional,
legitimate scoring errors at the admin's discretion.

To record a correction:

1. Select and load the applicable score day.
2. Select a participant from the matching cycle.
3. Enter the replacement points.
4. Enter a reason for the correction.
5. Submit the correction.

Replacement points must be between -3 and 5, inclusive.

The backend verifies that the requested score day is completed,
falls within the relevant cycle, and falls within the participant's
historical membership eligibility period.

Invalid corrections are rejected without creating a correction
record. The admin receives a validation error message.

Successful corrections create a new administrative history record.

Previous corrections and original submissions are preserved.
The latest correction takes precedence in score computation.

Corrections must not be used to award bonus points or extra credit.

Membership Lifecycle Behavior

The application automatically reconciles membership
lifecycle state through applicable participant access,
successful submissions, administrative membership views,
and report generation.

After four consecutive completed, eligible missed score
days, a member becomes automatically inactive effective
the following eligible score day.

Inactive score days do not incur missed-day penalties.

An eligible inactive member may submit valid points during
the normal scoring window. A successful valid submission
automatically reactivates the member.

Multiple inactivity and reactivation periods are supported
within a single cycle.

Membership inactivity does not independently remove a
participant from the submission choices. Archived or
departed participants are excluded as applicable.

The CLI can explicitly reconcile an existing started cycle:

```bash
python3 -m src.main system reconcile-lifecycle \
    --cycle-id spring26
```

Replace spring26 with the actual cycle identifier.

Repeated reconciliation must not generate duplicate
automatic membership events.

The current local application does not independently
reconcile lifecycle state in the background when no
application operation is running.

Reports behavior

Leaderboard report generation:

- Reconciles the selected cycle's membership lifecycle.
- Exports rank, participant ID, display name, and total points.
- Excludes archived participants.
- Supports optional inclusion of inactive members.
- Respects historical membership eligibility.
- Excludes inactive score days from scoring.
- Includes valid current score-day participation without
  applying premature missed-day penalties.

The UI and CLI use the same backend report service.

Local Data Files
The UI uses the same local JSON runtime files as the CLI.

Primary runtime files include:
data/participants.json
data/memberships.json
data/membership_events.json
data/submissions.json
data/corrections.json
data/cycles.json
data/system_events.json

These files represent runtime state and are not the configuration mechanism for client identity.

Customer-specific identity belongs in instance/config.py.

Local Smoke Test Checklist
Before a larger QA cycle, verify at least:
UI starts successfully
configured challenge name appears in the UI
configured gym name appears on the admin dashboard
configured admin name appears on the admin dashboard and reports page
submit page accepts valid submissions
invalid-window submission is rejected
successful submission shows recorded timestamp
corrections page filters eligible participants by score day
reports export successfully
archived participants do not appear in normal leaderboard export paths
participant access reconciles applicable lifecycle state
eligible inactive members remain available for submission
valid inactive-member submission triggers reactivation
admin membership state reflects reconciled lifecycle history
repeated reconciliation does not duplicate membership events
UI and CLI reports produce identical results for the same data

Automated Validation

Run the current focused validation pack:
python3 -m unittest tests.test_ui_alpha_regressions tests.test_ui_app_config tests.test_ui_config_helpers tests.test_submission_ui_service tests.test_runtime_config

Administrative correction validation:

```bash
python3 -m unittest \
    tests.test_correction_ops \
    tests.test_correction_service \
    tests.test_cli_correction \
    tests.test_corrections \
    tests.test_ui_alpha_regressions
```

This test pack verifies correction domain rules, persistence,
CLI integration, UI regression behavior, and existing scoring
override behavior.

Lifecycle and reporting validation:

```bash
python3 -m unittest -v \
    tests.test_lifecycle_evaluator \
    tests.test_lifecycle_service \
    tests.test_system_event_ops \
    tests.test_cli_lifecycle \
    tests.test_cli_submission \
    tests.test_report_service \
    tests.test_ui_alpha_regressions \
    tests.test_cli_report
```

Full automated validation:

```bash
./scripts/run.sh test
```

QA Sequence

The current intended sequence is:

1. Configure the local instance.
2. Complete outstanding local repairs.
3. Run automated validation.
4. Run integrated functional verification.
5. Run local smoke testing.
6. Complete documentation alignment and pre-trial review.
7. Run the full 14-score-day local acceptance trial.
8. Review acceptance findings.
9. Complete required pre-hosted work.
10. Prepare hosted deployment.

Accelerated functional verification does not replace the
real-time acceptance trial.

Hosted Deployment Note

The UI remains validated locally first.

A running local Flask development server is not a
production deployment.

Hosted deployment requires successful local acceptance
testing and completion of the required pre-hosted work.

Hosted validation must also address security, concurrent
operations, persistent storage, independent lifecycle
scheduling, and multi-device behavior.
