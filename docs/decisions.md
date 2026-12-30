# Decisions

This document records important architectural and product decisions for gym-challenge.

Entries are historical records of decisions, not a second current specification.
For current rules see [requirements](requirements.md); for implementation
and operations see [architecture](architecture.md) and [operations](operations.md).
Later decisions and approved audit contracts supersede earlier conflicting
entries. Historical filenames, dates and validation counts remain as recorded.

## 2026-04-09 — Config-first customer model

### Decision

gym-challenge is no longer treated as a one-gym, one-admin build.

Customer-specific identity and environment values must be handled through configuration, not through hardcoded route, service, template, or runtime logic.

### Rationale

The alpha repair cycle made it clear that retrofitting customer-specific values late creates unnecessary deployment friction and refactor work.

For a reusable client product, values such as challenge name, gym name, admin name, timezone, and secret key must be configurable from the beginning.

### Result

Customer-specific values are now expected to come from:

`instance/config.py`

Current config-driven values include:

- `CHALLENGE_NAME`
- `GYM_NAME`
- `ADMIN_NAME`
- `GYM_TIMEZONE`
- `SECRET_KEY`

### Carry-forward Rule

Future reusable client products should be designed config-first from the beginning.

If a project is likely to be reused across multiple customers, customer-specific values should go into configuration up front rather than being refactored later.

## 2026-04-09 — Runtime timezone must be configured

### Decision

Runtime timezone behavior must be configuration-driven and must not be hardcoded to a specific real-world timezone.

### Rationale

Scoring windows, score-day calculation, report elapsed-day cutoffs, and timestamp generation depend on timezone behavior. Hardcoding a timezone makes the product brittle and customer-specific.

### Result

Runtime code now uses configured timezone access through:

- `src/ui/config.py`
- `src/gymchallenge/runtime_config.py`

Default timezone is now UTC, but real customer instances should always set `GYM_TIMEZONE` explicitly.

### Carry-forward Rule

Do not hardcode customer timezones in runtime code for reusable products.

## 2026-04-09 — Admin identity must be configured

### Decision

Persisted admin identity must be configuration-driven and must not be hardcoded to a specific operator name.

### Rationale

Corrections, system events, reports, and admin-facing text should reflect the configured customer/operator identity, not a one-off build assumption.

### Result

Admin identity is now expected to come from:

`ADMIN_NAME`

Flask-context access uses:

`src/ui/config.py`

Non-Flask runtime access uses:

`src/gymchallenge/runtime_config.py`

### Carry-forward Rule

Do not hardcode operator/admin identity in reusable products.

## 2026-04-09 — Import standardization on src package paths

### Decision

The project standard import style is now src... package imports.

### Rationale

Mixed import styles created brittle execution behavior and required special handling in tests and command usage. Standardizing the import model reduces ambiguity and makes runtime behavior more predictable.

### Result

Project imports were standardized on src... package paths.

CLI usage is now expected to use module form:

```bash
python3 -m src.main --help
```

### Carry-forward Rule

Keep import style consistent across the repo. Avoid mixed package import styles in reusable products.

## 2026-04-09 — Secret key precedence model

### Decision

Flask secret key handling uses a clear precedence order:

1. Environment variable
2. Instance config
3. Development fallback

### Rationale

Hosted deployment should prefer environment-provided secrets, while local QA and customer-specific local instances still need a practical configuration path.

### Result

`SECRET_KEY` now supports:

- Environment override for hosted deployment
- Instance config for local/client instance setup
- Development fallback for local development only

### Carry-forward Rule

Secrets should not be permanently hardcoded for hosted deployment.

## 2026-04-09 — Local QA remains the gate before hosted deployment

### Decision

Hosted deployment is not the next step until the repaired config-driven build passes the next 7-day local QA cycle.

### Rationale

The alpha test exposed real failures that were not caught by earlier testing. The repaired build must earn trust under another controlled local QA cycle before being treated as a hosted release candidate.

### Result

Current release sequence remains:

```text
local repair and validation
→ docs/configuration alignment
→ next 7-day local QA
→ hosted deployment preparation
→ client release
```

### Carry-forward Rule

Do not skip the second full QA cycle after meaningful correctness and runtime-configuration repairs.

## 2026-12-24 — Administrative correction policy

### Decision

Administrative corrections are an exceptional, discretionary mechanism for resolving legitimate scoring errors.

Corrections are not intended to be advertised to participants as an alternative to submitting points within the normal scoring window.

Corrections must not be used to award bonus points or extra credit.

### Rationale

Corrections preserve scoring accuracy while maintaining participant accountability and an auditable administrative history.

The CLI and Flask UI must enforce the same correction rules.

### Result

Correction validation and persistence are centralized in:

- `src/gymchallenge/correction_ops.py`
- `src/gymchallenge/correction_service.py`

A correction must:

- Reference an existing cycle.
- Reference a participant who belongs to that cycle.
- Target a score day within the cycle date range.
- Target a historically eligible membership score day.
- Target a completed scoring day.
- Provide replacement points between -3 and 5, inclusive.
- Include a nonblank administrative reason.

A participant's current inactive status does not independently prevent correction of a historically eligible score day.

Corrections replace the applicable score value without modifying the original submission or independently establishing participation.

Multiple corrections for the same participant, cycle, and score day are permitted. Each correction is preserved in the audit history, with the latest correction taking precedence.

### Carry-forward Rule

All administrative correction entry points must use shared backend validation and persistence.

Bonus points and extra credit must be implemented through a separate mechanism before transitioning to hosted deployment.

## 2026-12-28 — Shared membership lifecycle reconciliation

### Decision

Automatic membership inactivity and reactivation must be processed through a shared backend lifecycle service rather than independent UI and CLI implementations.

Membership lifecycle transitions must be reconstructed chronologically using valid participation history, historical membership eligibility, applicable manual events, cycle boundaries, and a deterministic evaluation timestamp.

### Rationale

Previous acceptance testing exposed inconsistencies between stored membership state, automatic inactivity, submission-based reactivation, and leaderboard scoring.

Separate inactivity and reactivation processing paths made historical catch-up, repeated transitions, and consistent cross-interface behavior difficult to guarantee.

### Result

Lifecycle responsibilities are centralized in:

- `src/gymchallenge/lifecycle_evaluator.py`
- `src/gymchallenge/lifecycle_service.py`
- `src/gymchallenge/system_event_ops.py`

The shared lifecycle implementation supports:

- Four consecutive completed, eligible missed score days.
- Multiple inactivity and reactivation periods per cycle.
- Same-score-day inactivity and reactivation.
- Chronological historical catch-up.
- Membership eligibility and cycle boundary enforcement.
- Idempotent automatic event persistence.
- Reconciliation of stale derived membership state.
- Administrative membership events with required reasons.
- Consistent CLI, Flask UI, and leaderboard behavior.

The former separate CLI automatic inactivity and reactivation commands have been replaced by:

```bash
python3 -m src.main system reconcile-lifecycle --cycle-id <id>
```

### Local Execution Model

Local lifecycle processing is access-driven.

Reconciliation occurs through applicable participant UI access, successful submissions, administrative membership views, report generation, and explicit CLI execution.

The application does not currently run an independent background lifecycle scheduler.

### Hosted Transition

Independent scheduled lifecycle reconciliation remains deferred under HT-001.

The hosted scheduler must reuse shared backend lifecycle logic and support timezone-aware execution, daylight saving time, downtime recovery, idempotent persistence, concurrency safety, and operational execution history.

### Validation

On 2026-12-28, integrated functional verification passed against commit 3a25f32 using an isolated Git worktree, controlled evaluation timestamps, real JSON persistence, Flask request handling, and CLI command execution.

All 11 functional checkpoints passed.

The accelerated 14-score-day scenario confirmed:

- Two automatic inactivity transitions.
- Two automatic reactivation transitions.
- Same-score-day inactivity and reactivation.
- Three valid submissions.
- No duplicate lifecycle events.
- No additional transitions after cycle closure.
- Identical UI and CLI leaderboard results.
- Expected final score of -18 points.

This accelerated verification does not replace sustained real-time acceptance testing.

### Carry-forward Rule

All lifecycle execution paths must use the shared backend implementation.

The next local acceptance trial must exercise the lifecycle over a full 14-score-day cycle before the repaired application is considered ready to progress toward hosted deployment.

## 2026-12-29 — Isolated Demo Data Generation

### Decision

Retain the demo data generator as a developer-only development,
validation, and product demonstration utility.

Separate deterministic dataset generation from dataset persistence.

### Rationale

The previous implementation could overwrite normal runtime data,
used hardcoded timestamps, and contained inconsistent timezone
handling.

A self-contained synthetic dataset supports repeatable testing and
future product demonstrations without exposing customer information.

### Safety Requirements

- Require an explicit, new output directory.
- Reject existing destinations.
- Reject destinations within normal runtime storage.
- Reject symbolic link destinations.
- Preserve existing customer and demonstration datasets.
- Clean up newly created output directories when persistence fails.

### Production Distribution

Demo generation code, CLI commands, and associated demonstration
controls must be excluded from customer production releases.

A future developer-exclusive demonstration UI may reuse the shared
generation service within a separate demonstration environment.

Customer administrators must not receive access to demo generation.

### Validation

- Targeted automated tests: 29 of 29 passed.
- Full automated regression suite: 373 of 373 passed.
- Integrated functional verification: 8 of 8 checkpoints passed.

The isolated verification generated 12 synthetic participants,
92 valid submissions, and six automatic lifecycle events across
a 14-score-day cycle spanning a daylight saving time transition.

UI and CLI leaderboard results matched independently calculated
expected scores.

Repeated reconciliation produced no duplicate events.

## 2026-12-29 — Developer-Only Dataset Reset

### Decision

Retain dataset reset as a developer-only maintenance utility.

Remove the dataset reset action and associated controls from the
administrative Flask UI.

Expose the shared backend reset service through the development CLI.

### Rationale

Dataset reset was originally introduced to establish clean starting
conditions for local acceptance trials.

Routine customer administration should preserve historical challenge
data rather than provide unrestricted dataset destruction capabilities.

Separating reset logic from the interface allows future authorized
maintenance workflows to reuse the service without duplicating
business rules.

### Data Protection

- Require exact confirmation.
- Require a new, isolated backup destination.
- Preserve original file contents before modifying runtime storage.
- Record absent runtime files in the backup manifest.
- Abort when backup creation fails.
- Attempt recovery after failed reset writes.
- Retain the backup and report incomplete recovery when necessary.
- Preserve application configuration and existing exports.

Transactional persistence and concurrent maintenance safeguards will
be addressed during the hosted transition.

### Archival Action Integrity

Archive and restoration operations must only persist events when
the participant's archival state actually changes.

Repeated archive and restore requests must not create redundant
historical events or unnecessary storage writes.

The application must reject archive and restoration operations when
stored participant state contradicts archival history.

### Validation

- Targeted automated tests: 42 of 42 passed.
- Full automated regression suite: 404 of 404 passed.
- Isolated functional verification: 12 of 12 checkpoints passed.

### Production Distribution

Dataset reset modules, CLI commands, and associated controls must
be excluded from customer production distributions.

Future customer-accessible reset functionality would require an
explicit product decision and appropriate authorization, recovery,
and data-retention safeguards.

## 2026-12-29 — Deterministic Historical Correction Precedence

### Decision

Correction precedence is determined by the actual chronological
creation instant rather than the order in which correction records
are retrieved.

Creation timestamps are normalized to UTC before comparison.

When multiple corrections share an identical creation instant,
stored append order determines precedence, with the last appended
correction taking precedence.

Historical reports exclude corrections created after their
evaluation timestamp.

### Rationale

Correction history must remain deterministic across timezone
representations, daylight saving time transitions, and historical
report evaluation periods.

Administrative corrections must not retroactively alter participation
or membership lifecycle behavior.

### Consequences

- All correction records remain preserved.
- Original submissions remain unchanged.
- Corrections modify points only.
- Future corrections cannot influence earlier historical reports.
- CLI and UI reporting use the same correction precedence behavior.
- Timezone-aware correction creation timestamps are required.

### Validation

- Targeted automated tests: 60/60 passed.
- Full automated test suite: 410/410 passed.
- Isolated functional verification: 10/10 passed.
- CLI and UI leaderboard output verified as identical.

## 2026-12-28 — Archive-aware scoring and lifecycle processing

### Decision

Participant archival remains independent of cycle membership and membership lifecycle state.

The shared archive timeline reconstructs historical archival periods from existing system events. Submission validation, daily scoring, lifecycle evaluation, and reporting consume this history.

Archival exemptions are determined using the configured gym timezone and the scoring-window closing boundary.

Restoration resets the consecutive missed-day streak without independently reactivating an inactive membership.

### Data Integrity

Current participant archival state must agree with the complete archive and restoration event history.

The application rejects processing for an affected cycle when this relationship is inconsistent.

Archive and restore events are persisted before updating the participant archival flag, preserving the historical event and timestamp if the subsequent participant save fails.

This ordering does not provide an atomic transaction across JSON files. Transactional persistence remains a hosted-transition consideration.

If historical archive and restoration events are both missing, an otherwise consistent present-day flag may not reveal the missing period. The application must not fabricate unavailable historical information.

### Deferred Work

- Administrative archival integrity investigation and recovery interface.
- Participant deletion.
- Membership removal and deletion.
- Manual membership inactivity and reactivation controls in the administrative UI.

## 2026-12-29 — Cycle State and Operational Boundaries

### Decision

Retain historical, active, and planned cycles within the same
runtime dataset.

Cycle status remains derived from calendar dates, the configured
gym timezone, and the evaluation timestamp.

Only one cycle may possess active-cycle authority at any instant.

Centralize cycle creation and membership enrollment validation
and persistence in shared backend services.

New cycles cannot begin before the current local calendar date.
The minimum permitted cycle creation year advances automatically
on January 1.

Future-dated CLI submissions are prohibited. Valid historical
submissions remain supported.

### Rationale

Long-term customer operation requires accumulated historical
cycles and advance preparation of future challenges.

Normal operational workflows must remain isolated from cycles
that have not started or have already completed.

Shared backend validation prevents discrepancies between
CLI commands and UI administrative actions.

### Consequences

- Historical cycles remain preserved and accessible.
- Multiple non-overlapping planned cycles may coexist.
- Planned-cycle enrollment is permitted.
- Closed-cycle enrollment is prohibited.
- Advance enrollment does not initiate premature scoring.
- Ambiguous active-cycle authority prevents affected operational
  writes.
- Cycle creation year and date restrictions follow the configured
  gym timezone.
- Future submission timestamps are rejected before storage access.

### Validation

- Added 42 automated regression tests.
- Final targeted submission regression tests: 22/22 passed.
- Full automated test suite: 452/452 passed.
- Multiple-cycle functional verification: 14/14 passed.
- Historical and active CLI/UI leaderboard agreement verified.
- Dataset integrity rejection and recovery verified.

## 2026-12-29 — Chronological Administrative Display Integrity

### Decision

Administrative chronological sorting uses complete timezone-aware
timestamps normalized to UTC.

Human-readable timestamp labels must not determine chronological
ordering.

Correction records sharing identical creation instants display the
last appended correction first.

### Rationale

Lexicographical timestamp sorting can produce incorrect ordering
across timezone offsets and daylight saving time transitions.

Sorting minute-truncated display labels can also misorder records
created within the same minute.

### Consequences

- Submission, correction, and history views use a shared
  chronological sorting helper.
- Existing display formatting and supported filters are preserved.
- Full timestamp precision determines chronological ordering.
- Naive timestamps are rejected rather than assigned an assumed timezone.
- Administrative display operations do not alter stored records.

### Validation

- New automated regression tests: 12/12 passed.
- Expanded regression suite: 77/77 passed.
- Full automated test suite: 464/464 passed.
- Isolated functional verification: 12/12 passed.

## 2026-12-29 — Reporting and Audit Metadata Contracts

### Decision

Retain the existing four-column leaderboard CSV contract with
deterministic ranking and participant identifier tie-breaking.

Submission source remains provenance metadata rather than a
scoring or eligibility rule.

Automatic lifecycle events use the system actor. Administrative
actions use the configured administrative identity.

Participant-specific system events identify their participant.
System-wide dataset reset events use a null participant identifier.

### Rationale

Report output and audit metadata must have explicit and testable
contracts without introducing unnecessary additional behavior.

The underlying historical event records must remain available
independently of current administrative presentation limitations.

### Validation

Reviewed the current leaderboard calculation, CSV rendering,
submission source assignment, membership event persistence,
and system event implementation.

No additional code repair was required.

Expanded membership lifecycle history visibility remains deferred.

## 2026-12-30 — Inactive Score-Day Correction Handling

### Decision

Accept Option A from independent audit finding AUD-001.

Valid administrative corrections contribute to leaderboard
totals for eligible inactive score days without establishing
participation or modifying membership lifecycle state.

### Rationale

The previous implementation persisted valid administrative
corrections but excluded their points from leaderboard totals
when the corrected score day occurred during inactivity.

This contradicted the documented correction contract and
created unexplained discrepancies between administrative
history and reported scores.

### Implementation

The derived daily scoring representation now explicitly
identifies administrative corrections.

Leaderboard aggregation distinguishes historical membership
eligibility from active and inactive membership state.

Eligible corrected inactive score days contribute their
corrected points. Uncorrected inactive days contribute zero
points.

### Validation

- Independent audit defect reproduced before implementation.
- Eleven new regression tests added.
- Targeted automated tests: 83/83 passed.
- Full automated test suite: 475/475 passed.
- Isolated functional verification: 19/19 checks passed.
- UI and CLI report equivalence verified.
- Historical correction records preserved.
- Membership lifecycle behavior and reconciliation idempotence
  preserved.

### Status

Resolved before the next local acceptance trial.

## 2026-12-30 — Local Concurrent-Request Mitigation

### Decision

Retain JSON-based persistence during the local acceptance
trial while mitigating overlapping HTTP requests through
sequential application execution.

### Rationale

Independent audit finding AUD-002 demonstrated that overlapping
JSON read-modify-write operations could cause lost scores or
corrupted storage files.

The current local acceptance trial does not require concurrent
application processes or public network deployment.

A sequential request-processing configuration provides a
bounded mitigation without prematurely beginning the hosted
persistence transition.

### Implementation

The supported local Flask launcher explicitly disables
threading, interactive debugging, and automatic source
reloading, and binds to the local loopback interface.

Concurrent CLI and UI operations against the same runtime
dataset are prohibited during local acceptance testing.

### Validation

- Two launcher regression tests added.
- Full automated test suite: 477/477 passed.
- Isolated functional verification: 20/20 checks passed.
- Seventy competing HTTP submission requests processed.
- All sixty-one valid submissions preserved.
- Nine duplicate submissions rejected.
- No lost submissions or malformed JSON files.
- All 122 automatic lifecycle events preserved.

### Future Considerations

Permanent concurrency-safe persistence, cross-process
coordination, and transactional operations remain hosted
transition requirements.

### Status

Local mitigation complete. Permanent architectural
remediation deferred.
