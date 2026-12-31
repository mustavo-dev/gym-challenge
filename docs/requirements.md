# Requirements

This document owns the functional and business rules for gym-challenge. See [architecture](architecture.md) for fields and implementation, [operations](operations.md) for execution and release constraints, and [audit remediation](audits/audit-remediation.md) for approved changes not yet implemented. Requirements describe intended behavior; passing tests alone does not establish compliance.

## Product scope and configuration

The application must support recurring challenge cycles, participants, enrollment, daily submissions, missed-day scoring, membership lifecycle, corrections, leaderboards, archive/restore and administrative history. Normal customer interaction is UI-first. The CLI is for the developer/owner.

Customer identity, admin identity, challenge identity, timezone and application secrets must be configurable without customer-specific code or data rewrites. All time-dependent rules use the configured gym timezone. Missing, blank or invalid timezone configuration must prevent normal application operations. The participant submission page and admin dashboard must display the configured timezone and gym-local time.

## Score days and scoring

A score day is labeled by the local date on which its scoring window opens:

- From 20:00 inclusive until 12:00 the following day exclusive.
- A submission before noon belongs to the previous local date; noon through 19:59 is outside the scoring window.
- Valid daily submission and replacement correction points range from -3 through 5 inclusive.
- A completed eligible active day without valid participation ordinarily incurs -3 points; an open or future day must not incur a premature missed-day penalty.
- Days outside historical membership eligibility are excluded. Inactive and archival exemptions are defined below.
- All business scoring remains backend-authoritative; UI and CLI must use equivalent rules.

## Participants and archival

Administrators can create participants using nonblank first and
last names. Generated participant IDs must be stable, consistent
and collision-safe. Every newly created participant record must
explicitly include its archival state, initially false, distinct
from cycle-specific activity.

Participant creation requirements:

- CLI and UI participant creation must use the same backend
  validation and persistence service.
- Duplicate recorded first and last name combinations must be
  rejected regardless of capitalization or insignificant whitespace.
- When different individuals share the same first and last names,
  the administrator must distinguish them by including a middle
  initial in the first name field. If that remains insufficient,
  use a full middle name or another distinguishing name.
- Duplicate-name validation must include archived participants
  and legacy participant records.
- An existing archived participant must be restored rather than
  recreated when the same individual returns.
- Rejected creation attempts must not modify stored records.
- Existing participant identities and historical records must
  remain unchanged.

Archival controls normal operational visibility; archived participants cannot record new submissions (even backdated ones) and must be excluded from normal correction eligibility and active operational choices. Archive and restore must not create, remove, deactivate or reactivate memberships.

Historical archive/restore rules:

- Valid submissions before archival retain their points; submissions during an archived period are invalid.
- If archived immediately before a score day's closing cutoff, a participant without a valid submission is exempt from that day's missed penalty and streak increment. Archiving at or after cutoff does not erase a completed penalty.
- Restoration resets the missed-day streak. Restoration during an open window resumes accountability for that score day.
- Restoration does not independently reactivate an inactive membership.
- Historical submissions by restored participants must respect the archival state at the actual submission timestamp. Invalid historical records do not block a legitimate submission for that day.
- If current stored archival state disagrees with complete archive history, affected submission, correction, membership enrollment, manual membership lifecycle, reconciliation, and reporting operations must fail without modifying records. Do not fabricate events or timestamps.
- Currently archived participants cannot submit points, receive administrative corrections, enroll in cycles, or receive manual membership lifecycle changes. Restoration reestablishes normal operational eligibility without modifying existing historical records.

Historical cycle participation must remain reportable regardless of
subsequent archive, restoration, membership removal, or future deletion.
Completed-cycle reports preserve historical membership eligibility,
applicable scores, corrections, and archival exemptions.

Archived participants remain available in administrative history filters
without becoming eligible for normal operational changes.

Participant deletion implementation remains out of scope.

## Cycles

Administrators can create cycles with consistently generated IDs and names. A cycle's status is derived at evaluation time:

| Status | Meaning |
| --- | --- |
| Planned | Before the opening of the first score-day window |
| Active | From the opening of the first window until the final window closes |
| Closed | At or after the final window closes |

Creation rules:

- Season is spring, summer, fall or winter. New cycle start dates must be today or later in the configured gym timezone.
- The designated year must match the start day's year; eligible creation years run from the current local year through 2099.
- End day must be on or after start day and may fall in a subsequent calendar year.
- Reject duplicate cycle IDs and overlapping active windows.
- Multiple non-overlapping planned cycles and historical cycles may coexist. No more than one cycle may be active at any instant.
- Zero active cycles is valid. Multiple simultaneously active cycles constitute a dataset integrity violation. Submission processing, enrollment, lifecycle reconciliation, manual membership lifecycle changes, and report generation must reject ambiguous cycle authority before modifying persistent records.
- Backdated CLI submissions must respect both current cycle authority and cycle authority at the submission timestamp.
- Historical records remain available for inspection and reporting when cycle authority is unambiguous. Cycle creation restrictions do not remove or modify historical records.

## Membership eligibility

A membership links one participant to one cycle. Reject duplicate memberships, nonexistent participants or cycles, archived participants and new enrollment in closed cycles. Planned and active cycles accept new enrollment; advance enrollment preserves the actual enrollment timestamp without starting accountability prematurely.

Historical eligibility is independent of temporary inactivity:

- A join during an open window makes that score day eligible; a join during a closed gap makes the next score day eligible.
- A departure during an open window leaves that score day accountable; a departure during a closed gap leaves the preceding completed day as the last eligible day.
- Submission timestamps must be at or after joining and strictly before leaving, if a departure exists.
- Eligibility and scoring are always bounded by the associated cycle. A valid submission before departure retains its points.
- Use the same enrollment validation and persistence service from both interfaces.

## Submissions

The participant page must present eligible active-cycle participants (including eligible inactive members), exclude archived and departed participants, validate selection and points, and show a readable recording timestamp after success.

A valid submission must reference the correct existing cycle and membership, fall within its scoring window and historical eligibility, be timezone-aware, and pass the daily points limit. Only one valid submission per participant, cycle and score day is permitted. Future timestamps must be rejected before storage access.

Participant submission controls must be disabled outside the permitted scoring window. During the daily closed window of an active cycle, display the next opening time in the configured gym timezone. Backend validation remains authoritative, and closed-window page access must not prevent applicable lifecycle reconciliation.

Historical CLI submissions are permitted when otherwise eligible and must respect authoritative cycle selection at the supplied timestamp. UI and CLI must share validation and persistence.

Submission responses must accurately reflect persistence outcomes:

- Failed validation or persistence must not report success.
- A successfully persisted submission remains successful even if
  subsequent lifecycle reconciliation fails.
- Reconciliation failures must be logged and communicated separately
  from the submission result.
- Subsequent reconciliation must recover membership state without
  duplicating submissions or lifecycle events.

The administrative view exposes participant display name, submission timestamp, derived score day, points and source. Newest-first is the default; oldest-first, highest/lowest points and alphabetical name sorting are supported. Participant and points filters work independently of sorting.

## Administrative corrections

Corrections are replacement scores for legitimate errors, never bonus points or extra credit. Require an existing cycle and historically eligible membership, a completed score day inside the cycle, replacement points within the daily range and a nonblank reason.

A currently archived participant cannot receive corrections. After restoration, a completed score day that was exempt from scoring because of archival cannot receive a new correction. A valid submission on that day before archival (including a legitimate -3 submission) remains correctable when otherwise eligible. Evaluate archival history immediately before the score-day closing cutoff: archival beginning at or after cutoff does not erase completed accountability; restoration before cutoff resumes accountability, but restoration exactly at cutoff does not. Reject disallowed corrections without changing any stored records. Existing historical correction records remain preserved; legacy data review is separate.

The correction form must enforce the daily integer point limits, display only historically eligible nonarchived participants for the selected score day, and disable correction controls when no valid selection is available. The loaded correction score day is read-only. Backend validation remains authoritative.

Original submissions and every prior correction are preserved. For a participant, cycle and score day, the latest correction creation instant wins; identical instants are resolved by last append order. Compare actual instants, not formatted timestamps or local wall-clock values. Historical reports exclude corrections created after the evaluation timestamp.

A correction changes points only:

- It neither establishes participation nor resets the missed-day streak or changes lifecycle state.
- Valid corrections on historically eligible, completed inactive days contribute corrected points to the total (positive, zero or negative).
- Uncorrected inactive days contribute zero; corrections outside membership eligibility do not contribute.
- Inclusion in the leaderboard remains subject to reporting visibility rules.

Both interfaces must share validation and persistence; record the configured admin identity and timezone-aware creation timestamp.

## Membership lifecycle

- Four consecutive completed, eligible missed days trigger automatic inactivity effective the following eligible score day.
- Incomplete, future, out-of-membership and archival-exempt days must not count toward missed-day streaks; automatic inactivity must not occur outside cycle bounds.
- Inactive days incur no ordinary missed-day penalties. The correction rule above still applies.
- A valid submission by an eligible inactive member reactivates them on that score day. Reactivation takes precedence over inactivity on the same day.
- Multiple inactivity/reactivation periods must be supported in a cycle.
- Administrative inactivity/reactivation requires a valid effective score day, nonblank reason and configured admin identity. Future-effective events must not change current state prematurely.
- Reconcile chronologically, catching up missed transitions after periods without access; repeated reconciliation must not create duplicate automatic events.
- Use shared backend logic across submission, administration, CLI and reporting. Reporting must reconstruct historical state rather than solely trust the current membership flag.

Local processing is access-driven and explicit; independent scheduled lifecycle processing is deferred under HT-001 (see [operations](operations.md)).

## Leaderboard reports

The system must export a leaderboard for a selected started cycle. Closed cycles use their full score-day range; active cycles include completed days and valid participation in the current open score day, without premature penalties. Planned cycles do not generate reports.

- Respect membership eligibility, reconstructed lifecycle, archive exemptions, and applicable corrections; do not mix cycles.
- Exclude inactive memberships by default unless inclusion is explicitly requested.
- Active-cycle reports exclude currently archived participants. Completed-cycle reports preserve historical participants regardless of subsequent archival or restoration.
- Inactive membership filtering remains independent of participant archival status. Inactive-inclusive completed-cycle reports must include all historical cycle members.
- CSV columns, in order: Rank, Participant ID, Display Name, Total Points.
- Sort total points descending, then participant ID ascending; rank sequentially starting at one.
- UI and CLI must produce equivalent calculations and CSV for equivalent inputs and evaluation times.

## Administrative history and maintenance

Preserve records of score corrections, archive/restore, dataset reset and automatic/manual inactivity/reactivation. Automatic lifecycle events use the system actor; administrative actions record configured admin identity. Participant-specific events identify the participant; system-wide reset uses a null participant ID.

Administrative history currently exposes corrections and system events. Expanded membership-event visibility remains deferred. Corrections, submissions and history use complete chronological timestamp instants, retaining precision across UTC offsets and daylight-saving transitions; corrections with tied instants display last-appended first. Display sorting and filtering never modify stored records.

Developer-only dataset reset requires explicit confirmation and a recoverable pre-reset backup. Dataset reset and demo generation are not customer-facing production capabilities. See [operations](operations.md) and [CLI reference](cli-reference.md) for their safeguards.

## Nonfunctional and acceptance requirements

Local operation must use the sequential, loopback-only launcher, with debugging/reloading disabled, no competing process or CLI access to runtime data, and stopped-application backups. Production must enforce explicit secure secrets, authentication, server-side authorization and concurrency-safe transactional persistence before customer deployment.

Significant correctness/runtime repairs require automated regression coverage and functional retesting. Local smoke testing and a sustained 14-score-day trial must pass before hosted transition. See [operations](operations.md) for the release checklist and [audit remediation](audits/audit-remediation.md) for current scope.
