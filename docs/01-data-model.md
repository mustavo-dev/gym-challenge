# Data Model

This document describes the current data model for gym-challenge.

The current build still uses local JSON runtime storage. Customer-specific identity does **not** belong in these JSON runtime files. Customer-specific values belong in:

`instance/config.py`

The runtime JSON files store challenge state, not deployment identity.

## Runtime Data Files

The current runtime state is primarily stored in these files:

- `participants.json`
- `memberships.json`
- `membership_events.json`
- `submissions.json`
- `corrections.json`
- `cycles.json`
- `system_events.json`

These files are used by both the CLI and Flask UI.

## Participant Model

Participant records represent people who may join one or more challenge cycles.

### Fields

- `participant_id`
- `first_name`
- `last_name`
- `created_at`
- `archived`

### Notes

- `participant_id` is the stable identity used across memberships, submissions, corrections, and events
- Archived controls whether the participant is excluded from normal operational views
- Archived participants may still exist in historical records and system restore flows
- Participant-level visibility is controlled by archived.
- Participant identity and cycle membership activity are separate concepts.
- The former participant-level `active` field has been retired.
- Cycle-specific activity is represented by membership lifecycle state.

### Archival State and Historical Events

The participant's `archived` field represents their current global visibility state.

Historical archival periods are reconstructed from `participant_archived` and `participant_restored` events stored in `system_events.json`.

Each event's `created_at` timestamp establishes when the participant's archival state changed. Archive and restoration events are interpreted chronologically using timezone-aware timestamps.

The archive timeline is used to determine:

- Historical submission validity.
- Missed-day penalty exemptions.
- Restoration score days.
- Consecutive missed-day streak behavior.

The current `archived` field must agree with the complete recorded archive and restoration history. Historical evaluation timestamps must not be used to validate the participant's current stored archival state.

Archive history inconsistencies must be reported without inventing timestamps, fabricating historical events, or silently repairing stored records.

No additional archival fields are required in membership records.

## Cycle Model

Cycle records represent a challenge instance over a fixed date range.

### Fields

- `cycle_id`
- `name`
- `start_day`
- `end_day`
- `created_at`

### Notes

- Cycles define the valid score-day range for challenge scoring
- Cycles must not overlap
- Cycle identity is used by memberships, submissions, corrections, and reporting
- Cycle status is derived from cycle dates, configured gym timezone, and scoring-window boundaries.
- Derived cycle status is planned, active, or closed.
- The former persisted cycle-level `active` field has been retired.
- Existing runtime records containing the legacy field remain readable, but the field is no longer authoritative.

### Cycle Status and Authority

Cycle status is derived from the configured gym timezone,
the cycle's start and end dates, and the evaluation timestamp.

The supported derived states are:

| Status | Meaning |
|---|---|
| Planned | The cycle's opening timestamp has not been reached. |
| Active | The evaluation timestamp falls within the cycle's active window. |
| Closed | The cycle's final scoring window has closed. |

Multiple planned and historical cycles may coexist, but only one
cycle may be active at a given instant.

The backend must reject ambiguous active-cycle selection rather
than selecting a cycle based on storage order.

Cycle creation date and year restrictions apply only to newly
created cycles. Historical cycle records remain preserved.

## Membership Model

Membership records define whether a participant belongs to a specific cycle and what their current membership state is.

### Fields

- `cycle_id`
- `participant_id`
- `active_in_cycle`
- `joined_at`
- `left_at`
- `inactive_reason`
- `inactive_effective_score_day`

### Notes

- Membership records establish the relationship between a participant and a specific challenge cycle.
- Membership identity is determined by the combination of `cycle_id` and `participant_id`.
- `active_in_cycle` represents the reconciled membership state.
- `joined_at` and `left_at` establish the participant's historical membership eligibility period.
- A participant joining during an open scoring window becomes eligible for that score day.
- A participant joining between scoring windows becomes eligible when the next scoring window opens.
- A participant leaving during an open scoring window remains accountable for that score day.
- A participant leaving between scoring windows is accountable through the preceding completed score day.
- Membership eligibility remains independent of temporary active or inactive lifecycle status.
- `inactive_effective_score_day` identifies the effective score day of the current inactivity period.
- Reactivation clears `inactive_effective_score_day` while retaining `inactive_reason` as historical metadata.
- Membership state is reconciled from valid participation history and applicable administrative membership events.
- Stale automatically derived membership state can be repaired through lifecycle reconciliation.
- Manual inactivity must have a corresponding historical membership event.

### Enrollment and Cycle Status

A membership may be created before its associated cycle begins.

The membership's `joined_at` value records the actual enrollment
timestamp rather than an artificial timestamp representing the
cycle opening.

The `active_in_cycle` field represents membership lifecycle state,
not the derived operational status of the associated cycle.

Scoring accountability and automatic lifecycle evaluation remain
bounded by the cycle's scoring period and membership eligibility.

New memberships cannot be created for closed cycles.

## Membership Event Model

Membership events represent state transitions that affect cycle participation over time.

### Common Fields

- `event_id`
- `cycle_id`
- `participant_id`
- `event_type`
- `effective_score_day`
- `reason`
- `created_at`
- `actor`

### Typical Event Types

- `auto_inactive`
- `manual_inactive`
- `manual_reactivate`
- `auto_reactivate_submission`

### Notes

- Membership events preserve historical lifecycle transitions for a specific participant and cycle.
- `effective_score_day` identifies when a transition takes effect.
- `created_at` identifies when the event was recorded and may differ from the effective score day during historical catch-up processing.
- Automatic events use the system actor.
- Administrative events use the configured admin identity and require a nonblank reason.
- Multiple inactivity and reactivation events may exist for the same membership within a cycle.
- Reactivation takes precedence over inactivity on the same effective score day.
- Automatic lifecycle transitions are reconstructed from valid participation history and applicable manual events.
- Previously persisted automatic events are retained for historical auditability but are not the sole authority for lifecycle reconstruction.
- Automatic event persistence is idempotent using the combination of `cycle_id`, `participant_id`, `event_type`, and `effective_score_day`.
- Reconciliation persists missing automatic events and updates membership rows when their derived state changes.
- Future-effective administrative events do not change current membership state prematurely.

## Submission Model

Submission records represent participant daily score entries.

### Fields

- `submission_id`
- `cycle_id`
- `participant_id`
- `submitted_at`
- `points`
- `source`

### Notes

- `submitted_at` is interpreted using the configured gym timezone for score-day logic
- Duplicate submissions for the same participant and score day are not allowed
- Submission timestamps are used for admin visibility and auditability
- Score day is derived from timestamp plus configured timezone, not stored directly in the raw submission record

### Submission Source

The `source` field identifies the origin of a submission.

| Source | Meaning |
|---|---|
| `ui` | Participant submission through the Flask UI. |
| `manual` | Submission recorded through the CLI. |
| `demo` | Submission generated for an isolated demonstration dataset. |

Legacy records without a source field default to `manual` when loaded.

Submission source is provenance metadata. It does not independently
determine points, membership eligibility, participation, correction
precedence, or automatic lifecycle behavior.

## Correction Model

Correction records represent admin overrides for a participant’s score on a specific score day.

### Fields

- `correction_id`
- `cycle_id`
- `participant_id`
- `score_day`
- `new_points`
- `reason`
- `created_at`
- `admin`

### Correction Precedence

Corrections are append-only historical records. A subsequent
correction does not replace or delete an earlier correction record.

Correction precedence is determined by:

1. Participant, cycle, and score-day association.
2. Creation timestamp normalized to UTC.
3. Stored append order when creation instants are identical.

Correction creation timestamps must be timezone-aware.

Historical report generation considers only corrections created
at or before the report evaluation timestamp.

Corrections change daily points only. They do not establish
participation, reset missed-day streaks, or independently trigger
membership lifecycle transitions.

#### Correction Provenance in Derived Daily Scores

The scoring engine maintains correction provenance within its
derived `DailyScore` representation.

The derived representation contains:

- `points` — Applicable daily score after correction precedence.
- `participated` — Whether genuine participation occurred.
- `corrected` — Whether an administrative correction was applied.

The `corrected` field distinguishes explicit administrative
corrections from ordinary base scoring and missed-day penalties.

Correction provenance allows eligible inactive score days to
contribute corrected points without modifying participation
or membership lifecycle state.

The derived representation is not a persisted record and does
not introduce a new JSON storage field.

### Notes

- Corrections are administrative replacement scores, not additional points.
- Replacement points must be between -3 and 5, inclusive.
- Corrections must reference an existing cycle and a participant with historical membership eligibility for the requested score day.
- Corrections may only target completed score days.
- A nonblank administrative reason is required.
- Admin identity must come from the configured admin name.
- The `created_at` timestamp must be timezone-aware.
- The `score_day` field is stored as an ISO-formatted date.
- The `created_at` field is stored as an ISO-formatted datetime.
- Correction records are append-only.
- Multiple corrections for the same participant, cycle, and score day are permitted.
- The latest correction takes precedence during score computation.
- Corrections do not modify original submission records or independently establish participation.

## System Event Model

System event records represent important system-level actions.

### Common Fields

- `event_id`
- `event_type`
- `participant_id`
- `reason`
- `created_at`
- `actor`

### Example Event Types

- `dataset_reset`
- `participant_archived`
- `participant_restored`

### Notes

- System events support operational auditability.
- Participant archive and restore events identify the affected
  participant through `participant_id`.
- System-wide dataset reset events use a null `participant_id`.
- Administrative actions record the configured administrative identity.
- Creation timestamps identify when events were recorded and must
  be timezone-aware.
- Historical system events remain preserved during normal operation.
- Developer dataset reset replaces runtime history with a reset event
  after preserving the original dataset in a recoverable backup.

## Derived Display/View Models

The UI produces presentation-oriented records from stored runtime
data and derived domain values.

These records are not additional persistent data models.

| View model | Owning UI service |
|---|---|
| Administrative submission rows | `submission_ui_service.py` |
| Administrative correction rows | `correction_ui_service.py` |
| Administrative history rows | `history_ui_service.py` |
| Membership display rows | `membership_ui_service.py` |
| Cycle display rows | `cycle_ui_service.py` |
| Participant submission context | `submit_ui_service.py` |

Derived fields may include:

- Participant display names.
- Human-readable timestamps.
- Raw timestamps used for chronological sorting.
- Derived score days.
- Derived cycle status.
- Membership status labels and lifecycle metadata.
- Operational participant and cycle selection choices.

UI services own presentation shaping, filtering, and display ordering.

Backend services and domain modules remain authoritative for
validation, scoring, membership lifecycle behavior, cycle authority,
and persistence.

Report calculations and CSV generation are owned by the shared
`report_service.py` rather than individual UI services.

Derived presentation fields must not be written into persistent
runtime records unless explicitly introduced through a documented
data-model change.

## Identity and Configuration Boundary

Customer-specific identity is not part of the runtime JSON data model.

The following values are configuration-driven and belong in `instance/config.py` instead:

- `CHALLENGE_NAME`
- `GYM_NAME`
- `ADMIN_NAME`
- `GYM_TIMEZONE`
- `SECRET_KEY`

This separation matters because:

- Challenge state should remain portable
- Customer rollout should not require editing stored runtime data
- New client instances should be created through config, not code/data rewrites

## Relationship Summary

### Participant to Membership

One participant may have memberships in multiple cycles.

### Cycle to Membership

One cycle may contain many memberships.

### Membership to Membership Event

One membership may accumulate many events over time.

### Participant/Cycle to Submission

A participant may have multiple submissions within a cycle, but only one valid submission per score day.

### Participant/Cycle to Correction

A participant may have corrections tied to score days within a cycle.

### Participant to System Event

A participant may have system events such as archive/restore history.

## Runtime Behavior Implications

Correct runtime behavior depends on interpreting this data model with:

- Configured gym timezone
- config-driven admin identity
- archive-aware report behavior
- Correct membership timeline reconstruction
- Chronological lifecycle reconciliation
- Idempotent automatic event persistence
- Historical membership eligibility boundaries
- Correction precedence over base scoring
- elapsed-day-only active-cycle reporting

The JSON files alone do not define runtime behavior. Correct interpretation also depends on the authoritative domain logic, shared application services, and runtime configuration.
