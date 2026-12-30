# Gym Challenge — Developer Architecture

This document describes the internal implementation architecture
of gym-challenge for developers.

The [System Architecture Overview](architecture_overview.md)
provides the high-level application structure.

The [UI Architecture](ui-architecture.md) document provides
Flask-specific implementation and presentation responsibilities.

## Architectural Principles

The project follows a layered structure.

### Interface Layer

Handles CLI command parsing, Flask request handling, user interaction, and presentation of results.

### Application Service Layer

Coordinates domain validation and persistence for application operations shared by the CLI and Flask UI.

Shared services prevent runtime entry points from independently implementing business rules or record persistence.

### Domain Logic Layer

Contains all business rules:

- Scoring
- Participation rules
- Cycle logic
- Membership timelines
- Automation rules

### Storage Layer

Handles reading and writing JSON data.

### Data Layer

Local JSON files provide persistence.

## UI Integration Rule

CLI and UI entry points must delegate authoritative business validation to the domain logic layer.

Where a shared application service exists, both entry points must use that service to coordinate validation and persistence.

Entry points remain responsible for parsing user input, obtaining runtime configuration, loading required context, and presenting results or validation errors.

Business rules must not be independently duplicated across CLI and UI entry points.

## Application Architecture

```text
              INTERFACE LAYER

     CLI                      Flask UI
  src/main.py              src/ui/routes/
       |                         |
       +------------+------------+
                    |
                    v
          APPLICATION SERVICES

            cycle_service.py
            membership_service.py
            submission_service.py
            correction_service.py
            lifecycle_service.py
            report_service.py
                    |
          +---------+---------+
          |                   |
          v                   v
     DOMAIN LOGIC        STORAGE OPERATIONS

  scoring_engine.py      storage_json.py
  lifecycle_evaluator.py storage_ops.py
  membership_timeline.py membership_store.py
  membership_ops.py      membership_event_ops.py
  submission_ops.py      system_event_ops.py
  correction_ops.py      id_ops.py
  scoring_rules.py       data_paths.py
  scoring_time.py             |
  cycle_timeline.py           |
          |                   |
          +---------+---------+
                    |
                    v
              PERSISTENT DATA

          participants.json
          memberships.json
          membership_events.json
          submissions.json
          corrections.json
          cycles.json
          system_events.json

              REPORT OUTPUT

          exports/*.csv
```

Application services coordinate domain evaluation and storage operations. Domain evaluation remains independent of the interface initiating the operation.

The diagram represents the primary shared application workflows rather than every individual module dependency.

## Shared Submission and Correction Services

The submission and administrative correction workflows use shared application services to ensure consistent behavior across the CLI and Flask UI.

```text
CLI / Flask UI
      |
      v
Application Service
      |
      +--> Domain Validation
      |         |
      |         +--> Shared Scoring Rules
      |         +--> Membership Eligibility
      |         +--> Cycle and Scoring Time Rules
      |
      v
Storage Helpers
      |
      v
JSON Runtime Data
```

### Submission Workflow

- `submission_ops.py` provides submission validation.
- `submission_service.py` coordinates submission validation and persistence.
- `record_submission()` is the shared submission entry point.

### Administrative Correction Workflow

- `correction_ops.py` provides administrative correction validation.
- `correction_service.py` coordinates correction validation and persistence.
- `record_correction()` is the shared correction entry point.
- `CorrectionValidationError` provides structured validation errors.

Correction validation occurs before correction storage access, ID generation, or record persistence.

### Shared Scoring Rules

`scoring_rules.py` contains reusable scoring validation rules.

`daily_points_in_range()` enforces the inclusive daily points range of -3 through 5 for both submissions and corrections.

## Shared Cycle and Membership Services

Cycle creation and membership enrollment use shared backend
services independently of the calling interface.

### Cycle Creation Service

`src/gymchallenge/cycle_service.py`

Responsibilities include:

- Configured-timezone creation limits.
- Dynamic minimum creation year and start date.
- Season and cycle identifier validation.
- Date-range and calendar-year validation.
- Duplicate identifier rejection.
- Cycle window overlap prevention.
- Validated cycle persistence.

### Membership Enrollment Service

`src/gymchallenge/membership_service.py`

Responsibilities include:

- Cycle and participant existence validation.
- Planned and active cycle enrollment.
- Closed-cycle enrollment rejection.
- Archived participant rejection.
- Relevant archival and cycle integrity validation.
- Duplicate membership prevention.
- Validated membership persistence.

### Active-Cycle Authority

`select_active_cycle()` in `cycle_timeline.py` provides shared
active-cycle selection.

Zero active cycles represent a valid operational state.

Multiple simultaneously active cycles raise `CycleIntegrityError`.

Participant submissions and administrative lifecycle reconciliation
must not silently select between conflicting active cycles.

Historical inspection of stored cycle records remains available
for administrative diagnosis.

CLI submission timestamps are independently validated against
the authoritative current runtime timestamp before storage access.

## Shared Lifecycle Service

Membership lifecycle processing is centralized in:

`src/gymchallenge/lifecycle_service.py`

The shared service coordinates chronological transition evaluation, membership state reconciliation, and idempotent event persistence.

### Lifecycle Evaluation

`lifecycle_evaluator.py`

- Reconstructs automatic lifecycle transitions chronologically.
- Evaluates valid participation and consecutive completed missed score days.
- Applies historical membership eligibility boundaries.
- Incorporates applicable administrative membership events.
- Restricts automatic transitions to the eligible cycle period.
- Returns transitions without modifying or persisting data.

### Lifecycle Service Operations

`collect_lifecycle_transitions()`

- Filters memberships to the selected cycle.
- Filters submissions through shared submission validation.
- Computes daily participation history.
- Collects automatic lifecycle transitions for each membership.
- Returns transitions in deterministic chronological order.

`reconcile_membership_state()`

- Reconstructs derived membership state.
- Incorporates applicable administrative membership events.
- Resolves same-day inactivity and reactivation ordering.
- Repairs stale automatically derived membership state.
- Returns reconciled membership data without persisting it.

`reconcile_cycle_lifecycle()`

- Loads stored membership, submission, and event data.
- Collects lifecycle transitions for the selected cycle.
- Reconciles membership state.
- Persists missing automatic membership events.
- Updates membership rows when reconciled state changes.
- Returns newly persisted automatic events.

`record_manual_lifecycle_event()`

- Validates administrative lifecycle requests.
- Requires a nonblank administrative reason.
- Records an administrative membership event.
- Reconciles membership state when applicable.

### Lifecycle Persistence

`system_event_ops.py` provides idempotent automatic membership event persistence through:

`append_missing_lifecycle_events()`

Automatic event uniqueness is determined by:

- `cycle_id`
- `participant_id`
- `event_type`
- `effective_score_day`

Existing events are preserved. Repeated reconciliation does not generate duplicate automatic events.

Event persistence and membership-row persistence remain separate JSON storage operations. Transactional consistency and concurrent writes require additional consideration during the hosted transition.

The supported local Flask launcher mitigates overlapping
HTTP requests through sequential request processing.

This mitigation applies only to requests handled by a single
local application process. It does not provide cross-process
locking, multi-file transactions, or protection against
simultaneous CLI and UI operations.

The permanent persistence solution remains part of the hosted
transition.

### Lifecycle Integration Points

The shared lifecycle service is invoked through:

- Participant UI access during an active cycle.
- Successful UI submissions.
- Successful CLI submissions.
- Administrative membership views.
- Administrative CLI membership state changes.
- UI and CLI report generation.
- Explicit CLI lifecycle reconciliation.

The supported explicit reconciliation command is:

```bash
python3 -m src.main system reconcile-lifecycle \
    --cycle-id spring26
```

Separate automatic inactivity and automatic reactivation CLI commands have been retired.

### Reporting Integration

`report_service.py` coordinates leaderboard reporting.

Report generation reconciles the selected cycle before loading the updated runtime data.

Report construction uses reconstructed automatic lifecycle transitions and applicable administrative events to establish membership state and historical scoring eligibility.

Previously persisted automatic events remain available for auditability without being treated as unquestionable scoring authority.

### Local and Hosted Lifecycle Execution

The current local implementation performs lifecycle reconciliation on access and through explicit operations.

A continuously running background scheduler is not part of the current local implementation.

Independent scheduled execution, downtime recovery, concurrent operation safety, and scheduler execution history remain hosted-transition requirements under HT-001.

### Import and Testing Conventions

Imports should normally be declared at module level unless a specific dependency or runtime requirement justifies a local import.

Unit tests must patch dependencies where they are looked up by the code under test.
