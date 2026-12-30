# CLI Specification

## `cycle`

- `cycle create --season <spring|summer|fall|winter> --year <YYYY> --start <YYYY-MM-DD> --end <YYYY-MM-DD>`
- `cycle list`

### Cycle Rules

- Creating a future cycle is allowed
- Cycle status is automatically derived from dates and scoring window
- A cycle cannot be created if its active window overlaps an existing cycle's active window
- Only one cycle may be active at a time

New cycle creation uses the shared backend cycle creation service.

Additional creation requirements:

- The start day must be on or after today's date in the configured
  gym timezone.
- The minimum creation year advances automatically on January 1.
- The supported maximum cycle year is 2099.
- The designated year must match the start day's year.
- The end day must be on or after the start day.
- Cycles may extend across calendar-year boundaries.
- Duplicate cycle identifiers and overlapping cycle windows
  are rejected.

These restrictions do not remove or modify existing historical cycles.

### `cycle show`

Displays detailed information about a specific cycle.

Example:

```bash
python3 -m src.main cycle show --cycle-id fall26
```

Output includes:

- `cycle_id`
- Name
- `start_day`
- `end_day`
- Derived cycle status (planned | active | closed)
- Cycle active window
- Summary counts (participants, submissions, events)

This command is intended for administrative inspection and debugging.

## `participant`

### `participant add`

Registers a new participant.

```bash
python3 -m src.main participant add \
    --first Luke \
    --last Walker
```

Both arguments are required.

The application generates a participant identifier used by subsequent membership, submission, and correction operations.

## `membership`

### `membership add`

Adds an existing participant to a challenge cycle.

```bash
python3 -m src.main membership add \
    --cycle-id spring26 \
    --participant-id walker-luke-01
```

Both arguments are required.

Membership eligibility is established using the recorded join timestamp and configured scoring-window rules.

Membership enrollment uses the shared backend membership service.

Enrollment is permitted for planned and active cycles only.

Requests are rejected when the specified cycle or participant
does not exist, the cycle is closed, the participant is archived,
or relevant dataset integrity validation fails.

Repeating an otherwise valid enrollment command for an existing
membership does not create another membership record.

### Membership State Changes

Administrative membership state changes are recorded as historical membership events.

Supported lifecycle commands:

- `membership deactivate --cycle-id <id> --participant-id <id> --effective-day YYYY-MM-DD --reason "..."`
- `membership reactivate --cycle-id <id> --participant-id <id> --effective-day YYYY-MM-DD --reason "..."`

Both commands require an existing cycle, an existing membership, an eligible effective score day, and a nonblank administrative reason.

Administrative identity and event creation timestamps use runtime configuration.

Previous membership events are preserved. Current membership state is reconciled from applicable administrative events and reconstructed automatic lifecycle transitions.

Future-effective administrative events do not change current membership state before becoming applicable.

## `submission`

### `submission add`

Records a participant score submission.

```bash
python3 -m src.main submission add \
    --cycle-id spring26 \
    --participant-id walker-luke-01 \
    --points 4
```

Required arguments:

- `--cycle-id`
- `--participant-id`
- `--points`

Optional argument:

- `--submitted-at` — ISO 8601 submission timestamp. Defaults to the current runtime timestamp.

Example with an explicit historical submission timestamp:

```bash
python3 -m src.main submission add \
    --cycle-id spring26 \
    --participant-id walker-luke-01 \
    --points 4 \
    --submitted-at "2026-03-06T21:00:00+01:00"
```

### Submission Rules

- The specified cycle and membership must exist.
- The participant must be eligible at the submission timestamp.
- The submission timestamp must be timezone-aware.
- The submission must fall within a valid scoring window and cycle score-day range.
- Points must be between -3 and 5, inclusive.
- Duplicate submissions for the same participant, cycle, and score day are rejected.

The CLI and Flask UI use shared submission validation and persistence.

Successful CLI submissions trigger lifecycle reconciliation using the current evaluation timestamp.

A valid submission from an eligible inactive member can produce automatic reactivation.

Explicit submission timestamps must be timezone-aware and must
not represent a future instant.

Historical submissions remain permitted when their timestamps
satisfy the original cycle window, scoring window, membership
eligibility, archival, and duplicate-submission requirements.

Future submission timestamps are rejected before runtime storage
is accessed.

Submission validation must reject ambiguous active-cycle authority
at the supplied submission timestamp.

## `system`

### `system reconcile-lifecycle`

Reconstructs and reconciles membership lifecycle transitions for a selected cycle.

```bash
python3 -m src.main system reconcile-lifecycle \
    --cycle-id spring26
```

Rules:

- The specified cycle must exist.
- Planned cycles are rejected.
- Active and closed cycles may be reconciled.
- Reconciliation uses the configured gym timezone.
- Membership history is evaluated chronologically.
- Automatic inactivity and submission-based reactivation are processed together.
- Missing automatic membership events are persisted.
- Membership records are updated when their derived state changes.
- Repeated reconciliation must not create duplicate events.

This command replaces the former separate automatic inactivity and automatic reactivation commands.

Date-range arguments are no longer required because reconciliation evaluates the membership's eligible cycle history through the current evaluation timestamp.

### `system generate-demo-data`

Generates a deterministic, self-contained synthetic dataset for
development, validation, and controlled demonstrations.

Required arguments:

- `--cycle-id`
- `--from-day`
- `--to-day`
- `--output-dir`

Optional arguments:

- `--participants` — Defaults to 30.
- `--seed` — Defaults to 42.
- `--miss-rate` — Defaults to 0.2.

Example:

```bash
python3 -m src.main system generate-demo-data \
    --cycle-id demo26 \
    --participants 30 \
    --from-day 2026-03-01 \
    --to-day 2026-03-14 \
    --seed 42 \
    --miss-rate 0.2 \
    --output-dir /tmp/gym-challenge-demo26
```

The output directory must not already exist. Its parent directory
must exist.

The generator creates all seven runtime JSON files using synthetic
participant information and cycle-relative, timezone-aware timestamps.

Generation and persistence are handled by separate backend components.

The command rejects existing output directories, symbolic link
destinations, and destinations within the normal runtime data directory.

Generation does not modify the application's active runtime dataset.

Generated datasets may be loaded into a separate development or
demonstration environment for lifecycle, scoring, and reporting
validation.

Demo generation is a developer-only utility and must be excluded from
customer production releases.

### `system reset-dataset`

Backs up and resets the complete local runtime dataset.

This command is a developer-only maintenance utility intended for
controlled testing and deliberate clean-start preparation.

Required arguments:

- `--confirm` — Must be exactly `RESET`.
- `--backup-dir` — New directory for the pre-reset backup.

Example:

```bash
python3 -m src.main system reset-dataset \
    --confirm RESET \
    --backup-dir /tmp/gym-challenge-pre-reset-backup
```

The application must be stopped before performing a dataset reset.

The reset operation:

- Preserves the original contents of all existing runtime JSON files.
- Records previously absent files in a backup manifest.
- Rejects existing backup destinations.
- Rejects backup destinations within the runtime data directory.
- Aborts if backup creation fails.
- Clears runtime records.
- Reinitializes system history with a dataset reset event.
- Preserves existing configuration and report exports.
- Attempts recovery if a reset write fails.
- Retains the backup if recovery fails.

The reset event records the configured administrative identity and
gym-local timestamp.

The local JSON implementation is intended for exclusive maintenance
operations and does not provide a multi-file database transaction.

Dataset reset functionality must be excluded from customer production
distributions.

## `correction`

### `correction add`

Records an administrative score correction.

```bash
python3 -m src.main correction add \
    --cycle-id <id> \
    --participant-id <id> \
    --score-day YYYY-MM-DD \
    --points N \
    --reason "..."
```

All five arguments are required.

Multiple corrections may be recorded for the same participant,
cycle, and score day.

The correction with the latest chronological creation timestamp
takes precedence. If creation instants are identical, the last
appended correction takes precedence.

All previous correction records are preserved.

Corrections modify daily points without altering the original
submission, participation status, or membership lifecycle.

### Correction Rules

- The specified cycle must exist.
- The participant must belong to the specified cycle.
- The score day must fall within the cycle date range and the participant's historical membership eligibility period.
- The scoring window for the requested score day must have closed.
- Replacement points must be between -3 and 5, inclusive.
- A nonblank administrative reason is required.

Historically eligible score days may be corrected regardless of the participant's current inactive status.

Corrections are appended as new records without modifying original submissions or previous correction records.

The latest correction takes precedence during score computation.

The correction creation timestamp and admin identity are obtained from runtime configuration and configured timezone behavior.

The CLI uses the same correction validation and persistence service as the Flask admin UI.

Invalid corrections are rejected before correction persistence.

Corrections may be recorded for eligible, completed score days
during periods of membership inactivity.

Corrected points contribute to leaderboard totals, but do not
establish participation or reactivate the membership.

Uncorrected inactive score days remain exempt from missed-day
penalties.

The CLI and UI use the same correction scoring rules.

## `report`

Generates and exports a leaderboard for a selected cycle.

```bash
python3 -m src.main report --cycle-id spring26
```

Optional argument:

- `--include-inactive`

Report generation reconciles the selected cycle's lifecycle before computing leaderboard results.

The reporting period is derived from the cycle dates, configured gym timezone, and current evaluation timestamp.

Closed cycles use their complete score-day range.

Active cycles include completed score days and applicable current score-day participation without prematurely applying missed-day penalties.

Reports exclude archived participants from normal export paths and exclude inactive members unless explicitly requested.

CSV exports are written to:

`exports/leaderboard_<cycle_id>.csv`

CSV columns:

- Rank
- Participant ID
- Display Name
- Total Points

The CLI and Flask UI use the same backend report service.

## Archive-Aware Submission and Reporting Behavior

The CLI uses the same shared archive-aware submission, scoring, and lifecycle services as the Flask UI.

Currently archived participants cannot record new submissions, including backdated submissions.

For restored participants, historical submissions are validated against the archival state at their actual submission timestamp.

Invalid historical submissions do not prevent a legitimate submission for the same score day.

Report generation and lifecycle reconciliation respect historical archival exemptions and restoration streak resets.

If stored participant archival state contradicts the archive and restoration event history, the affected cycle must not be reconciled or reported until the inconsistency has been resolved.
