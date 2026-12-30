# Gym Challenge UI Runbook

This document explains how to configure, run, and validate the gym-challenge UI locally.

The UI is now **config-driven** for customer-specific values. Do not hardcode customer identity or timezone into runtime code.

For the full configuration model and release process, see:

`docs/configuration-and-release.md`

## Purpose

Use this runbook when:

- Preparing a local QA instance
- Validating a repaired build
- Smoke testing UI behavior
- Preparing a customer-specific local instance before hosted deployment

## Prerequisites

From the repository root, activate the virtual environment:

```bash
source .venv/bin/activate
```

## Required Local Configuration

Create this file before running the UI:

`instance/config.py`

Example template:

```python
CHALLENGE_NAME = "Spring Nutrition Challenge"
GYM_NAME = "Example Gym"
ADMIN_NAME = "Example Admin"
GYM_TIMEZONE = "America/New_York"
SECRET_KEY = "replace-with-a-long-random-secret"
```

Notes:

- `CHALLENGE_NAME` controls challenge identity in the UI
- `GYM_NAME` controls gym identity shown in admin views
- `ADMIN_NAME` controls admin-facing identity and persisted admin metadata
- `GYM_TIMEZONE` controls scoring window logic, score-day calculation, report elapsed-day cutoff logic, and runtime timestamps
- `SECRET_KEY` is required for proper Flask session/flash behavior

For hosted deployment later, environment-provided `SECRET_KEY` is preferred.

## Start the UI

Run:

```bash
python3 run_ui.py
```

### Local Operation Safeguards

During local acceptance testing:

- Run only one application server against the runtime dataset.
- Use the supported `run_ui.py` launcher.
- Perform normal application interaction through the UI.
- Do not execute CLI operations against the runtime dataset
  while the application server is running.
- Stop the application before copying or backing up runtime data.
- Preserve a daily runtime data backup at a consistent point
  during the trial.
- Do not modify application source code during the trial.

The local application is not authorized for public network
exposure.

Sequential request processing mitigates overlapping HTTP
operations but does not provide permanent transactional
storage protection.

Expected local address:

`http://127.0.0.1:5000`

## Start the CLI

Run:

```bash
python3 -m src.main --help
```

Use the CLI for direct data operations, setup tasks, and validation support.

## UI Entry Points

### Participant Page

`/submit`

Use this page for participant daily score submission.

### Admin Dashboard

`/admin`

Use this page for admin navigation and access to system operations.

## Admin Sections

Current admin pages:

- `/admin`
- `/admin/participants`
- `/admin/memberships`
- `/admin/submissions`
- `/admin/corrections`
- `/admin/cycles`
- `/admin/reports`
- `/admin/system`
- `/admin/history`

## Current Runtime Behavior Notes

### Config-driven Identity

The UI now reads challenge, gym, admin, and timezone values from config.

Customer-specific rollout should be performed through `instance/config.py`, not by editing route or template code.

### Configured Timezone Behavior

The gym timezone is now configured through:

```python
GYM_TIMEZONE = "America/New_York"
```

The configured timezone affects:

- Submission window evaluation
- score-day calculation
- elapsed-day cutoff for active-cycle reports
- Displayed submission timestamps
- runtime-generated timestamps in the UI layer

### Submit Success Feedback

The submit page now shows a human-readable recorded timestamp after successful submission.

### Admin Submissions Visibility

The admin submissions page now exposes score day and uses improved timestamp sorting.

### Corrections Flow

Administrative corrections are intended for exceptional, legitimate scoring errors at the admin's discretion.

To record a correction:

1. Select and load the applicable score day.
2. Select a participant from the matching cycle.
3. Enter the replacement points.
4. Enter a reason for the correction.
5. Submit the correction.

Replacement points must be between -3 and 5, inclusive.

The backend verifies that the requested score day is completed, falls within the relevant cycle, and falls within the participant's historical membership eligibility period.

Invalid corrections are rejected without creating a correction record. The admin receives a validation error message.

Successful corrections create a new administrative history record.

If an administrator needs to correct a previously corrected score,
another correction may be recorded for the same participant,
cycle, and score day.

The most recently created correction determines the applicable
daily points. When creation timestamps represent the same instant,
the last recorded correction takes precedence.

All previous corrections and original submissions remain preserved
in the historical records.

Correcting a missed day's points does not convert that day into
a participated day or prevent automatic inactivity.

Corrections must not be used to award bonus points or extra credit.

Administrators may correct eligible, completed score days
during periods of membership inactivity.

The corrected points contribute to the participant's leaderboard
total without reactivating the membership or changing historical
participation records.

If the participant remains inactive, the corrected total is
available when generating an inactive-inclusive leaderboard.

Uncorrected inactive score days do not incur missed-day penalties.

## Administrative Display Ordering

Submission and history views default to newest-first chronological
ordering and support oldest-first ordering.

The submissions page also supports:

- Highest points.
- Lowest points.
- Alphabetical participant name.
- Participant filtering.
- Points filtering.

Corrections are displayed newest first. Identical correction creation
instants respect last-appended-first precedence.

Chronological ordering compares actual timestamp instants, including
across daylight saving time transitions and different timezone offsets.

Filtering and sorting do not modify stored records.

## Cycle Creation and Membership Enrollment

### Creating a Cycle

The administrative cycle creation form defaults to the current
year in the configured gym timezone.

A new cycle cannot begin before the current local calendar date.

Selecting a different year constrains the available start dates
to that calendar year. The end date may extend into a subsequent year,
but cannot precede the selected start date.

When the calendar year changes, the minimum creation year and
earliest start date update when the page is loaded.

The backend rejects invalid dates, outdated creation years,
duplicate cycle identifiers, and overlapping cycle windows.

### Enrolling Participants

Administrators may enroll participants in planned or active cycles.

Advance enrollment does not initiate scoring or missed-day penalties
before the cycle's scoring period begins.

Closed cycles remain accessible through membership filters and
historical reports but cannot accept new memberships.

### Cycle Integrity Errors

If multiple cycles are simultaneously active, participant
submissions become temporarily unavailable.

The administrator must review the stored cycle records and
resolve the overlapping windows before resuming the affected
operational workflows.

## Membership Lifecycle Behavior

The application automatically reconciles membership lifecycle state through applicable participant access, successful submissions, administrative membership views, and report generation.

After four consecutive completed, eligible missed score days, a member becomes automatically inactive effective the following eligible score day.

Inactive score days do not incur missed-day penalties.

An eligible inactive member may submit valid points during the normal scoring window. A successful valid submission automatically reactivates the member.

Multiple inactivity and reactivation periods are supported within a single cycle.

Membership inactivity does not independently remove a participant from the submission choices. Archived or departed participants are excluded as applicable.

The CLI can explicitly reconcile an existing started cycle:

```bash
python3 -m src.main system reconcile-lifecycle \
    --cycle-id spring26
```

Replace spring26 with the actual cycle identifier.

Repeated reconciliation must not generate duplicate automatic membership events.

The current local application does not independently reconcile lifecycle state in the background when no application operation is running.

## Archive and Restoration Operations

Archive and restore actions are available from the administrative System page.

Archiving removes a participant from normal operational views and submission choices without deleting their participant record, changing cycle enrollment, or independently changing membership inactivity state.

Restoration returns the participant to normal operational visibility and resets their missed-day streak. An inactive membership still requires a valid submission or explicit administrative reactivation.

Archived score days are exempt from missed-day penalties when the participant remains archived at the scoring-window cutoff. Valid submissions recorded before archival retain their points.

Restoring a participant during an open scoring window makes them accountable for that score day.

### Archive History Integrity Errors

If the stored archival flag disagrees with historical system events, the application prevents affected lifecycle reconciliation, reporting, and submission processing.

Participants receive a service-unavailable message directing them to contact an administrator.

Administrators receive diagnostic information identifying the affected participant and the inconsistent archival states.

Recovery requires investigating `participants.json` and `system_events.json`, verifying the original historical records, and correcting the inconsistency using reliable information.

Do not invent missing timestamps or use ordinary archive and restore actions to conceal an unresolved inconsistency.

A dedicated administrative recovery interface is deferred.

## Reports Behavior

Leaderboard report generation:

- Reconciles the selected cycle's membership lifecycle.
- Exports rank, participant ID, display name, and total points.
- Excludes archived participants.
- Supports optional inclusion of inactive members.
- Respects historical membership eligibility.
- Excludes inactive score days from scoring.
- Includes valid current score-day participation without applying premature missed-day penalties.

The UI and CLI use the same backend report service.

## Local Data Files

The UI uses the same local JSON runtime files as the CLI.

Primary runtime files include:

- `data/participants.json`
- `data/memberships.json`
- `data/membership_events.json`
- `data/submissions.json`
- `data/corrections.json`
- `data/cycles.json`
- `data/system_events.json`

These files represent runtime state and are not the configuration mechanism for client identity.

Customer-specific identity belongs in `instance/config.py`.

## Local Smoke Test Checklist

Before a larger QA cycle, verify at least:

- [ ] UI starts successfully
- [ ] Configured challenge name appears in the UI
- [ ] Configured gym name appears on the admin dashboard
- [ ] Configured admin name appears on the admin dashboard and reports page
- [ ] Submit page accepts valid submissions
- [ ] invalid-window submission is rejected
- [ ] Successful submission shows recorded timestamp
- [ ] Corrections page filters eligible participants by score day
- [ ] Reports export successfully
- [ ] Archived participants do not appear in normal leaderboard export paths
- [ ] Participant access reconciles applicable lifecycle state
- [ ] Eligible inactive members remain available for submission
- [ ] Valid inactive-member submission triggers reactivation
- [ ] Admin membership state reflects reconciled lifecycle history
- [ ] Repeated reconciliation does not duplicate membership events
- [ ] UI and CLI reports produce identical results for the same data

## Automated Validation

Run the current focused validation pack:

```bash
python3 -m unittest tests.test_ui_alpha_regressions tests.test_ui_app_config tests.test_ui_config_helpers tests.test_submission_ui_service tests.test_runtime_config
```

Administrative correction validation:

```bash
python3 -m unittest \
    tests.test_correction_ops \
    tests.test_correction_service \
    tests.test_cli_correction \
    tests.test_corrections \
    tests.test_ui_alpha_regressions
```

This test pack verifies correction domain rules, persistence, CLI integration, UI regression behavior, and existing scoring override behavior.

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

## QA Sequence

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

Accelerated functional verification does not replace the real-time acceptance trial.

## Hosted Deployment Note

The UI remains validated locally first.

A running local Flask development server is not a production deployment.

Hosted deployment requires successful local acceptance testing and completion of the required pre-hosted work.

Hosted validation must also address security, concurrent operations, persistent storage, independent lifecycle scheduling, and multi-device behavior.
