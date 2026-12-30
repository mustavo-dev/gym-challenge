# Architecture and data model

This is the developer reference for the current local implementation. Business rules belong in [requirements](requirements.md); setup and release constraints belong in [operations](operations.md).

## System structure

```text
CLI (src/main.py)          Flask UI (src/ui/app.py)
        |                         |
        +------------+------------+
                     |
             Application services
                     |
         +-----------+-----------+
         |                       |
    Domain logic           Storage helpers
         |                       |
         +-----------+-----------+
                     |
             data/*.json
                     |
              exports/*.csv
```

The five logical layers are interfaces, application services, domain logic, storage and persistent data. Interfaces parse input, obtain runtime configuration and context, delegate validation/persistence and present results. Application services coordinate domain rules and storage; domain logic must remain independent of UI and CLI. Storage helpers must not redefine business rules.

Customer-specific values stay in instance configuration rather than data files or hardcoded routes/templates. Flask-context configuration helpers live in `src/ui/config.py` (`get_ui_timezone()`, `get_admin_actor_name()`); non-Flask runtime uses `src/gymchallenge/runtime_config.py`. Both interfaces resolve configuration relative to the repository and share timezone validation. CLI configuration is initialized after argument parsing and before command execution. Flask validates configuration at application startup. Automated tests may supply explicit isolated configuration.

## Shared backend

Modules below are relative to `src/gymchallenge/`.

| Workflow | Service | Domain responsibilities |
| --- | --- | --- |
| Cycle creation | `cycle_service.py` | `cycle_ops.py`, `cycle_timeline.py`: identifiers, date/year boundaries, overlap and derived cycle status |
| Enrollment | `membership_service.py` | `membership_ops.py`, `membership_timeline.py`: membership eligibility and state |
| Submission | `submission_service.py` | `submission_ops.py`: validation; `record_submission()` coordinates persistence |
| Correction | `correction_service.py` | `correction_ops.py`: validation; `record_correction()` persists append-only corrections |
| Lifecycle | `lifecycle_service.py` | `lifecycle_evaluator.py`, `membership_timeline.py`, `archive_timeline.py`: reconstruct chronological transitions |
| Reporting | `report_service.py` | `scoring_engine.py`: derived daily points, reconstructed lifecycle, leaderboard and CSV |
| Developer demo | `demo_data_generator.py`, `demo_data_service.py` | Separate deterministic generation and isolated persistence |
| Developer reset | `dataset_reset_service.py` | Exclusive backup, reset and recovery |

`scoring_time.py` owns score-day windows and eligibility dates. `scoring_rules.py` exposes `daily_points_in_range()` for shared submission and correction bounds. `select_active_cycle()` in `cycle_timeline.py` provides selection authority and raises `CycleIntegrityError` on multiple active cycles. `ArchiveIntegrityError` identifies contradictions in current archive flags versus event history. Correction validation raises `CorrectionValidationError` before correction storage access, ID generation or persistence.

Storage helpers include `storage_json.py`, `storage_ops.py`, `data_paths.py`, `id_ops.py`, `participant_store.py`, `membership_event_ops.py` and `system_event_ops.py`. `models.py` defines domain objects; `loaders.py` converts stored JSON rows. Legacy module usage is subject to AUD-021; this map is not an exhaustive dependency list.

## Lifecycle and report integration

`lifecycle_evaluator.py` reconstructs automatic transitions from valid participation, applicable administrative events, archival history, evaluation time and eligibility bounds, without persisting data.

The shared lifecycle service provides:

- `collect_lifecycle_transitions()`: filter cycle memberships and valid submissions, derive participation and return chronological transitions.
- `reconcile_membership_state()`: reconstruct membership state and repair stale automatically derived state without persistence.
- `reconcile_cycle_lifecycle()`: load runtime context, reconstruct transitions, persist missing automatic events and update changed membership rows; return newly persisted events.
- `record_manual_lifecycle_event()`: validate administrative requests, record the reasoned event and reconcile when applicable.

`append_missing_lifecycle_events()` in `system_event_ops.py` deduplicates automatic events using cycle, participant, event type and effective score day. Previously persisted automatic events are audit history, not unquestionable scoring authority.

Call sites include participant access during an active cycle, successful submissions from either interface, administrative membership views (started cycles), CLI manual state changes, reports and explicit CLI reconciliation. Planned cycles are excluded from reconciliation. The local app has no continuously running scheduler.

`report_service.py` reconciles the selected cycle before loading updated context. Report construction uses reconstructed automatic transitions and applicable administrative events rather than trusting stale persisted state. Both interfaces use the same report calculation and CSV rendering.

Membership-row writes and event writes are separate JSON operations. Sequential local HTTP processing does not protect concurrent processes or supply multi-file transactions. See [operations](operations.md) for local safeguards and hosted requirements.

## Flask UI

Routes in `src/ui/routes/` parse request fields, delegate to UI/backend services and return templates, redirects, flash messages or exports. UI services shape display rows, format timestamps, and filter/sort data; they do not own authoritative business rules.

Example: `GET /admin/submissions` → `admin_routes.py` → `submission_ui_service.py` → load records, derive score days and names, sort/filter → render `admin/submissions.html`.

Example: `POST /submit` → `participant_routes.py` → configured time and submission context → shared submission service → lifecycle reconciliation → redirect and feedback.

| Derived view | Owning UI service under `src/ui/services/` |
| --- | --- |
| Submission rows | `submission_ui_service.py` |
| Correction rows | `correction_ui_service.py` |
| Administrative history | `history_ui_service.py` |
| Membership rows | `membership_ui_service.py` |
| Cycle rows | `cycle_ui_service.py` |
| Participant submission context | `submit_ui_service.py` |

`timestamp_sort.py` exposes `timestamp_sort_key()`, normalizing full timezone-aware timestamps to UTC before chronological comparisons. Presentation fields (including names, formatted timestamps, derived score days/status labels and selection choices) are not persisted.

Cycle form JavaScript synchronizes year and start/end date controls; backend validation is authoritative. Membership views distinguish historical cycle filters from enrollment choices. UI manual membership transitions and full membership event history are deferred. See [user guide](user-guide.md) for actual UI workflows.

## Persistent data model

All seven files below live under `data/` and are shared by both interfaces. They contain challenge state, not customer configuration. Dates use ISO-formatted date strings; persisted timestamps are timezone-aware ISO datetime strings.

### Participants — `participants.json`

Fields: `participant_id`, `first_name`, `last_name`, `created_at`, `archived`.

The stable ID relates participants to memberships, submissions, corrections and events. The legacy participant-level `active` field is retired. Global `archived` must agree with the complete recorded archive/restore history, independently of any historical report evaluation timestamp. Historical periods are reconstructed from system event `created_at` instants; no archival fields are needed on membership records.

### Cycles — `cycles.json`

Fields: `cycle_id`, `name`, `start_day`, `end_day`, `created_at`.

Cycle status is derived from dates, gym timezone and evaluation time. The legacy persisted `active` field is retired; existing records containing it remain readable but it is not authoritative.

### Memberships — `memberships.json`

Fields: `cycle_id`, `participant_id`, `active_in_cycle`, `joined_at`, optional `left_at`, optional `inactive_reason`, optional `inactive_effective_score_day`.

Unique key: cycle and participant. `active_in_cycle` is reconciled lifecycle state, not cycle status or global visibility. Join/leave timestamps determine historical eligibility; enrollment records actual join time. Reactivation clears the effective inactivity score day while retaining inactive reason as historical metadata. Manual inactivity requires a corresponding event.

### Membership events — `membership_events.json`

Fields: `event_id`, `cycle_id`, `participant_id`, `event_type`, `effective_score_day`, `reason`, `created_at`, `actor`.

Types: `auto_inactive`, `manual_inactive`, `manual_reactivate`, `auto_reactivate_submission`.

The effective score day and recorded creation instant may differ during catch-up. Multiple events can exist per membership; automatic persistence uses the uniqueness key defined above.

### Submissions — `submissions.json`

Fields: `submission_id`, `cycle_id`, `participant_id`, `submitted_at`, `points`, `source`.

Score day is derived from timestamp and configured timezone, not stored directly. Source is provenance only:

| Source | Meaning |
| --- | --- |
| `ui` | Participant Flask submission |
| `manual` | CLI submission (also legacy default if omitted) |
| `demo` | Synthetic demonstration data |

### Corrections — `corrections.json`

Fields: `correction_id`, `cycle_id`, `participant_id`, `score_day`, `new_points`, `reason`, `created_at`, `admin`.

Records are append-only and reference historical membership. The derived `DailyScore` model has `points` (applicable points), `participated` (genuine participation) and `corrected` (explicit administrative correction applied). Correction provenance distinguishes corrections from ordinary missed-day scoring, including while inactive. It does not change the persisted schema.

### System events — `system_events.json`

Fields: `event_id`, `event_type`, `participant_id`, `reason`, `created_at`, `actor`.

Types: `dataset_reset`, `participant_archived`, `participant_restored`. Reset uses a null participant ID and replaces runtime history only after recoverable backup; normal operations preserve historical records.

### Relationships

A participant can join many cycles; a cycle can have many members. The membership pair links its lifecycle events, submissions and corrections. A participant can also have system-level events independently of cycle membership. A participant's valid submissions are unique by cycle and derived score day, while multiple corrections per score day are retained.

## Development conventions and future design

- Import dependencies at module level unless a specific requirement justifies a local import.
- Patch dependencies where the tested code looks them up; prefer real service and storage integration tests for critical workflows.
- Keep routes thin, presentation fields separate, shared business validation authoritative and configuration private.
- The local JSON storage and Flask UI can evolve toward a hosted service/API and database-backed persistence. Independent lifecycle scheduling, durable scheduler audit history and transactional consistency are future hosted work; see the [operations release gates](operations.md).
