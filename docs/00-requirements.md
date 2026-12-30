# Requirements

This document defines the current functional expectations for gym-challenge.

The system is intended to support a recurring gym challenge using a Python CLI and Flask UI, with customer-specific identity and runtime values provided through configuration.

## Product Scope

gym-challenge must support:

- Participant management
- Cycle management
- Membership management
- Participant daily score submission
- Admin corrections
- Leaderboard report generation
- System archive/restore operations
- History visibility for important admin/runtime events

The system is currently validated locally first and prepared for later hosted deployment after QA.

## Configuration Requirements

The system must support customer-specific configuration through:

`instance/config.py`

The following values must be configurable without changing core code:

- `CHALLENGE_NAME`
- `GYM_NAME`
- `ADMIN_NAME`
- `GYM_TIMEZONE`
- `SECRET_KEY`

The system default timezone may be UTC, but real customer instances must be expected to set `GYM_TIMEZONE` explicitly.

Customer rollout should be achieved through configuration changes, not customer-specific code edits.

## Participant Requirements

### Participant Records

The system must allow an admin to create participants.

Each participant record must include:

- Participant ID
- First name
- Last name
- Created timestamp
- Archival state

Participant IDs must be generated consistently and avoid collisions.

### Archived Participants

Archived participants must be excluded from normal operational flows.

Archived participants must not appear in:

- Normal leaderboard export paths
- Normal correction eligibility paths
- Normal active participant operational views

Archived participants may still be accessible through the system/archive restore path.

### Archive and Restoration Requirements

- Archival is a participant-level visibility state, independent of cycle membership.
- Archiving or restoring a participant must not add, remove, deactivate, or reactivate their cycle membership.
- Archived participants cannot record new submissions.
- Valid submissions recorded before archival retain their historical points.
- Submissions recorded during an archival period are invalid.
- Participants archived before a scoring window closes are exempt from the missed-day penalty for that score day if no valid submission exists.
- Archival at or after the scoring-window cutoff does not remove previously incurred penalties.
- Archived score days do not increase the consecutive missed-day streak.
- Restoration resets the consecutive missed-day streak.
- Restoration during an open scoring window resumes accountability for that score day.
- Restoration does not independently reactivate an inactive membership.
- Archive and restoration history must be considered during scoring, lifecycle reconstruction, and reporting.
- Inconsistent archival state and event history must prevent reconciliation and reporting for the affected cycle without modifying existing records.

## Cycle Requirements

The system must allow an admin to create challenge cycles.

Each cycle must include:

- Cycle ID
- Cycle name
- Start day
- End day
- Created timestamp

Cycle IDs and names must be generated consistently. Cycle status is derived from the cycle dates and configured scoring-window boundaries.

The system must reject overlapping cycle windows.

### Cycle Creation and Operational Boundaries

- Cycle creation must use the configured gym timezone.
- A new cycle cannot begin before the current local calendar date.
- The minimum permitted creation year is the current local calendar year.
- The designated cycle year must match the start day's year.
- A cycle may extend into a subsequent calendar year.
- Multiple non-overlapping future cycles may coexist.
- No more than one cycle may be active at any instant.
- Ambiguous active-cycle authority must prevent normal submissions
  and affected lifecycle processing.
- Completed cycles must remain available for historical reporting
  and administrative review.
- Historical submissions may be recorded through the CLI when
  otherwise eligible.
- Future-dated submissions must be rejected before persistence.

## Membership Requirements

The system must allow an admin to add participants to a cycle.

Each membership must include:

- Cycle ID
- Participant ID
- active-in-cycle state
- Joined timestamp
- Optional left timestamp
- Optional inactive reason
- Optional inactive effective score day

The system must reject duplicate memberships for the same participant and cycle.

Membership timeline behavior must support:

- Joined state
- Inactive state
- Reactivated state
- Left state

### Membership Enrollment Requirements

- Participants may be enrolled in planned or active cycles.
- New enrollment in a closed cycle must be rejected.
- Enrollment requires an existing cycle and an existing,
  non-archived participant.
- Duplicate memberships must not be persisted.
- Advance enrollment must preserve the actual enrollment timestamp.
- Membership in a planned cycle must not initiate missed-day
  penalties or automatic membership lifecycle transitions.
- CLI and UI enrollment must use the same backend validation
  and persistence service.

## Submission Requirements

### Participant Submission Page

The system must provide a participant-facing page for daily score submission.

The submit page must:

- List eligible participants for the active cycle
- Reject invalid participant selection
- Reject invalid score values
- Reject duplicate submissions for the same participant and score day
- Reject submissions outside the configured valid scoring window
- Show a human-readable recorded timestamp after successful submission

### Submission Timing

Submission behavior must use the configured gym timezone.

The score-day window must be enforced using configured runtime timezone behavior rather than hardcoded timezone assumptions.

### Submission Visibility

The admin submissions view must provide:

- Participant display name
- Submission timestamp
- Score day
- Points
- Source
- Reliable sort behavior by timestamp and other supported filters

Administrative submission sorting must compare complete chronological
timestamp instants rather than formatted display strings.

Newest-first ordering is the default. Oldest-first, highest-points,
lowest-points, and alphabetical participant sorting must remain
available.

Participant and points filters must operate independently of the
selected sort order.

Chronological sorting must remain accurate across timezone offsets,
daylight saving time transitions, and differences in timestamp precision.

## Correction Requirements

The system must allow an admin to create administrative corrections for legitimate scoring errors.

Each correction must include:

- Correction ID
- Cycle ID
- Participant ID
- Score day
- Replacement points
- Reason
- Created timestamp
- Admin identity

Correction validation must enforce the following requirements:

- The specified cycle must exist.
- The participant must belong to the specified cycle.
- The score day must fall within the cycle date range.
- The score day must fall within the participant's historical membership eligibility period.
- The scoring window for the requested score day must have closed.
- Replacement points must be between -3 and 5, inclusive.
- A nonblank administrative reason must be provided.

Corrections may target historically eligible score days regardless of the participant's current inactive status.

The corrections page must support filtering participant choices by score day and matching cycle.

Corrections must override base scoring for the relevant participant and score day without modifying the original submission or independently establishing participation.

Multiple corrections for the same participant, cycle, and score day must be permitted and preserved for administrative auditing.

Correction precedence and historical reporting requirements:

- Corrections modify daily points without modifying participation
  status or the original submission record.
- When multiple corrections exist for the same participant, cycle,
  and score day, the correction with the latest creation instant
  takes precedence.
- Correction timestamps are compared chronologically, regardless
  of timezone representation or daylight saving time transitions.
- When correction creation instants are identical, the last
  appended correction takes precedence.
- Historical reports must exclude corrections created after the
  report evaluation timestamp.
- All correction records must remain available for historical
  review and auditing.

CLI and UI correction workflows must use the same backend validation and persistence logic.

Correction timestamps and scoring eligibility calculations must use configured timezone behavior.

Corrections must not be used to award bonus points or extra credit.

### Corrections During Membership Inactivity

- Eligible inactive score days normally contribute zero points.
- Valid administrative corrections override the points assigned
  to an eligible inactive score day.
- Uncorrected inactive score days remain exempt from missed-day
  penalties.
- Corrected points contribute to leaderboard totals without
  establishing participation, resetting missed-day streaks,
  or changing membership lifecycle state.
- Corrections remain subject to historical membership eligibility,
  completed scoring windows, and daily scoring limits.
- Inactive participants remain subject to the applicable leaderboard
  visibility rules.

## Scoring Requirements

The system must support daily score computation for cycle members.

The scoring system must support:

- Valid participation points
- missed-day penalty behavior
- Correction override behavior
- score-day calculation based on configured timezone

Scoring behavior must remain backend/domain authoritative.

UI behavior must not silently introduce alternate scoring rules.

## Auto-Inactive and Reactivation Requirements

- A cycle member becomes automatically inactive after four consecutive completed, eligible score days without a valid submission.
- Automatic inactivity becomes effective on the following score day, provided that day falls within the member's eligible cycle period.
- Incomplete and future score days must not contribute to consecutive missed-day calculations.
- Days outside the participant's membership eligibility period must not contribute to inactivity calculations.
- Inactive score days must not incur missed-day penalties.
- A valid submission from an eligible inactive member must automatically reactivate that member on the applicable score day.
- Administrative score corrections must not independently establish participation or trigger automatic reactivation.
- Multiple inactivity and reactivation periods must be supported within a single cycle.
- Reactivation must take precedence over inactivity when both transitions occur on the same score day.
- Administrative inactivity and reactivation events must include a nonblank reason and configured admin identity.
- Membership lifecycle processing must respect the configured gym timezone and historical membership eligibility.
- Lifecycle reconciliation must reconstruct transitions chronologically, including transitions missed during periods without application access.
- Repeated reconciliation must not create duplicate automatic membership events.
- The CLI, Flask UI, and reporting services must use shared backend lifecycle logic.
- Reporting must reflect reconstructed membership history rather than relying solely on the stored current membership state.
- Automatic inactivity must not be generated outside the cycle date range.

The local application performs lifecycle reconciliation through application access, valid submissions, administration, reporting, and explicit CLI reconciliation.

Independent scheduled lifecycle processing is deferred to the hosted transition under HT-001.

## Report Requirements

The system must allow leaderboard report export for a selected cycle.

Leaderboard report generation must:

- Export a CSV containing the following columns in order:
  - Rank
  - Participant ID
  - Display Name
  - Total Points
- Sort participants by total points in descending order.
- Resolve tied totals by participant ID in ascending order.
- Assign sequential ranking numbers beginning at one.
- Exclude archived participants from normal export paths.
- Exclude inactive memberships by default unless their inclusion
  is explicitly requested.
- Support configured runtime timezone behavior.
- Include completed score days and valid participation during
  the current open score day without applying premature
  missed-day penalties.
- Respect historical membership eligibility, inactivity,
  reactivation, archival exemptions, and applicable corrections.
- Produce equivalent leaderboard calculations and CSV output
  through the CLI and UI for equivalent report inputs and
  evaluation timestamps.

Historical cycles must remain reportable without including scores
or membership events belonging to other cycles.

Planned cycles must not produce leaderboard reports.

## System / History Requirements

The system must support system-level maintenance actions including:

- Developer-only dataset reset through the CLI, requiring explicit
  confirmation and a recoverable pre-reset backup.
- Dataset reset must not be accessible through customer-facing
  administrative interfaces or included in customer production
  distributions.
- Participant archive.
- Participant restore.

The system must persist historical records for:

- Administrative score corrections.
- Participant archival and restoration.
- Developer dataset reset.
- Automatic membership inactivity.
- Submission-based automatic membership reactivation.
- Manual membership inactivity and reactivation.

Automatic membership lifecycle events must record the system actor.

Administrative actions must record the configured administrative
identity.

Participant-specific events must identify the affected participant.
System-wide dataset reset events must use a null participant identifier.

Administrative history currently provides correction and system-event
visibility with chronological ordering and supported filtering.

Expanded administrative visibility of membership lifecycle events
remains a deferred feature. The underlying membership event records
must nevertheless be persisted and preserved for historical
reconstruction and future administrative review.

## Runtime Requirements

### CLI Runtime

The CLI must run using module invocation:

```bash
python3 -m src.main --help
```

### UI Runtime

The Flask UI must be able to run locally using:

```bash
python3 run_ui.py
```

### Local Execution and Persistence Safety

The supported local UI launcher must:

- Bind to the local loopback interface.
- Process incoming HTTP requests sequentially.
- Disable interactive debugging.
- Disable automatic source reloading.

Local acceptance testing must not use concurrent CLI operations
or multiple application processes against the same runtime
dataset.

Runtime data backups must be performed while application
operations are stopped.

Permanent concurrency-safe and transactional persistence is
required before hosted deployment.

### Secret Key Behavior

The Flask UI resolves its secret key using the following precedence:

1. Environment-provided `SECRET_KEY`.
2. Instance configuration `SECRET_KEY`.
3. Built-in development fallback.

The current development fallback is intended exclusively for isolated
local development and testing.

Production deployment must require an explicitly configured,
nonblank secret and must prevent the development fallback from being
used.

Production secret enforcement, authentication, and server-side
authorization must be implemented and verified before hosted
customer deployment.

Environment-provided secrets are preferred for hosted operation.

## Quality and Validation Requirements

Before hosted deployment or client release, the system must pass:

- Automated validation
- Local smoke testing
- The required sustained local QA cycle (14 score days for the next v1.2 acceptance trial)

Meaningful repairs to correctness or runtime behavior must be followed by retesting before release.
