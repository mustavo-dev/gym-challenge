# Changelog

## [1.3.0-rc.1] — 2026-12-31

- Independent follow-up audit found the v1.3 development baseline conditionally ready for local acceptance, subject to two procedural conditions.
- Added five owner-approved missing automated regression checks and historical archival-exempt day correction validation with regression and isolated UI/CLI verification.
- Updated the 14-day acceptance plan, manual workbook, evidence procedures and transfer instructions; retained the successful synthetic cross-device rehearsal and historical records.
- Release candidate prepared; exact frozen commit and Day 0 readiness to be recorded before live testing. Sustained local acceptance and hosted deployment remain pending.
- See [audit remediation](docs/audits/audit-remediation.md) for evidence, follow-up findings and deferred work.

## [1.3.0-dev] — 2026-12-31

### Version Transition

- Established v1.3 as the next local acceptance candidate following
  substantial architectural, behavioral and integration repairs
  completed during the v1.2 repair and independent audit remediation
  phase.
- Retained all historical development, acceptance testing and audit
  records associated with previous software versions.
- Established a new 14-score-day acceptance trial to validate the
  repaired application under sustained real-time operation.
- Introduced release-candidate versioning to distinguish active
  development, frozen acceptance builds and validated local releases.
- Hosted deployment remains deferred pending successful local
  acceptance and explicit authorization to begin the hosted transition.

### Acceptance Trial Preparation — AUD-003

- Established the new 14-day acceptance trial package and
  independent scoring verification workbook.
- Completed accelerated application verification across all
  14 score days with 28 successful leaderboard comparisons.
- Verified encrypted cross-device transfer and continued
  operation through final cycle closure.
- Validated 564 automated tests on both development devices.
- Corrected development environment dependency drift and
  established pinned runtime dependency verification.
- Completed all approved local independent audit remediation
  items. Follow-up audit and release candidate freeze remain
  pending.

## [1.2.0-dev] — 2026-06-08

- **Bug:** Participants never went inactive during UI operation, even after 4 consecutive missed days. The -3 penalty kept accumulating indefinitely instead of stopping after day 4.
- **Root cause:** `detect_auto_inactive` and `detect_auto_reactivate` only existed as manual CLI commands. The Flask UI never called them.
- **Fix:** Added _run_auto_inactive_and_reactivate() to `src/ui/routes/participant_routes.py`, triggered after every successful submission save. Runs the inactive pass first, reloads membership state, then runs the reactivation pass.
- **Test fix:** Three SimpleNamespace mocks in `tests/test_ui_alpha_regressions.py` updated to include `start_day` and `end_day`.
- **Beta data backfill:** Ran `python3 -m src.main system apply-auto-inactive --cycle-id spring26 --from 2026-04-20 --to 2026-04-26` once to correct P5's stale membership record.
- **Result:** 95/97 tests passing. 2 pre-existing failures in `test_demo_data_generator.py` are unrelated and deferred.

### Acceptance Trial Outcome — 2026-06-28

The seven-day v1.2 acceptance trial validated the repaired inactive/reactivation workflow under sustained use.

The trial confirmed that participant reactivation could occur through normal UI submission flow, but it also exposed additional scoring and membership-state inconsistencies. By Day 6, membership state and leaderboard output were no longer aligned for multiple participants.

Known issues from the trial include:

- Membership state displayed inconsistently between admin views.
- Multiple participants were shown inactive unexpectedly.
- Leaderboard scoring became incorrect for several participants.
- Participant status visibility remained insufficient for admin troubleshooting.

The v1.2 build remains in development and is not ready for hosted deployment or release. Defects discovered during the acceptance trial remain pending investigation and repair.

### Repair and Validation Update — 2026-12-24

#### Administrative Correction Repairs

- Centralized administrative correction validation in `correction_ops.py`.
- Centralized correction persistence in `correction_service.py`.
- Updated CLI and Flask administrative correction workflows to use the same validation and persistence service.
- Restricted corrections to completed score days within the relevant cycle and historical membership eligibility period.
- Required a nonblank administrative reason for each correction.
- Preserved append-only correction history and latest-correction precedence.
- Extracted shared daily points range validation into `scoring_rules.py` for use by submissions and corrections.
- Added automated correction validation, persistence, CLI integration, and UI regression coverage.

#### Maintainability Improvements

- Consolidated administrative route imports at module level.
- Updated affected test mock targets to reflect the consolidated imports.
- Removed an unused import from the CLI entry point.

#### Validation

- 215 of 215 targeted regression tests passed.
- Local acceptance testing remains required before release or hosted deployment preparation.

### Repair and Validation Update — 2026-12-28

#### Shared Membership Lifecycle Repair

- Implemented chronological automatic lifecycle transition reconstruction through `lifecycle_evaluator.py`.
- Added shared lifecycle collection, membership reconciliation, and persistence through `lifecycle_service.py`.
- Enforced historical membership eligibility and cycle boundaries during lifecycle evaluation.
- Restricted missed-day inactivity calculations to completed, eligible score days.
- Supported multiple automatic inactivity and reactivation periods within a single cycle.
- Supported inactivity and reactivation on the same score day.
- Added idempotent automatic membership event persistence.
- Added reconciliation of stale derived membership state.
- Centralized administrative membership event recording with required reasons and configured administrative identity.

#### Application Integration

- Integrated shared lifecycle reconciliation into participant UI access and successful UI submissions.
- Integrated lifecycle reconciliation into administrative membership views.
- Integrated shared lifecycle processing into CLI submissions and administrative membership state changes.
- Replaced separate CLI automatic inactivity and reactivation commands with `system reconcile-lifecycle`.
- Integrated shared lifecycle reconstruction into UI and CLI leaderboard reporting.
- Preserved historical membership events while deriving automatic lifecycle behavior from valid participation history and applicable administrative events.

#### Validation

- Full automated suite: 321 of 323 tests passed.
- Two outstanding demo data generator errors remain unresolved.
- Integrated functional verification: 11 of 11 checkpoints passed against commit `3a25f32`.
- Functional verification used an isolated Git worktree, controlled evaluation timestamps, real JSON persistence, Flask request handling, and CLI command execution.
- A simulated 14-score-day cycle produced two inactivity transitions, two reactivation transitions, and three valid submissions.
- UI and CLI leaderboard results matched the expected final score of -18 points.
- Repeated reconciliation did not duplicate automatic events.
- Closed-cycle reconciliation generated no additional lifecycle transitions.

#### Documentation

- Updated requirements, data model, CLI specification, architectural decisions, architecture diagrams, UI runbook, configuration guidance, and release direction.
- Documented access-driven local lifecycle execution.
- Retained independent scheduled lifecycle execution as hosted-transition work under HT-001.

#### Release Status

Shared lifecycle repair implementation and accelerated functional verification are complete.

Remaining local defects, outstanding test errors, and the next 14-score-day real-time acceptance trial must be addressed before release progression.

The application remains at version 1.2.0-dev.

#### Redundant State-model Cleanup — Repair 02A

- Removed obsolete participant-level active state.
- Removed obsolete persisted cycle-level active state.
- Retained archive state for global participant visibility.
- Retained derived cycle status as the authoritative cycle-state representation.
- Retained membership-level `active_in_cycle` for lifecycle participation state.
- Removed the unused `has_active_cycle` function and its obsolete unit test.
- Removed misleading global activity status from the administrative participant page.
- Preserved compatibility with existing JSON records containing legacy active fields.

Validation:

- Cycle operations and timeline tests: 11 of 11 passed.
- Full automated suite: 320 of 322 passed.
- The two existing demo data generator errors remain.
- No new regression failures were introduced.

#### Archive and Restoration Lifecycle Correctness — Repair 02B

Implementation:

- Added chronological archive and restoration timeline reconstruction.
- Enforced archive-aware submission validation across CLI and UI.
- Preserved valid historical submissions and prevented invalid archival submissions from blocking legitimate submissions.
- Exempted applicable archived score days from missed-day penalties and lifecycle streak progression.
- Reset consecutive missed-day streaks upon restoration without independently reactivating inactive memberships.
- Integrated archival history into shared lifecycle reconciliation and leaderboard reporting.
- Added archival state consistency validation and controlled UI error handling.
- Preserved historical archive and restoration events before updating participant visibility flags.

Validation:

- Targeted automated regression tests: 119/119 passed.
- Full regression suite: 347/349 passed, with two previously known demo-data generator errors and no newly introduced failures.
- Isolated accelerated 14-score-day functional verification: 19/19 checks passed.
- Expected and actual final leaderboard score: -12.
- Persisted archive and restoration events: 4.
- Persisted automatic inactivity events: 1.
- Persisted automatic reactivation events: 1.
- Valid submissions: 3.
- CLI and UI leaderboard CSV outputs matched.
- Integrity errors preserved all existing stored records.
- Repeated closed-cycle reconciliation remained idempotent.

Implementation and accelerated functional verification are complete. Final acceptance remains subject to successful completion of the remaining repairs and the next sustained acceptance trial.

### Repair and Validation Update — 2026-12-29

#### Demo Data Generator — Repair 03

- Repaired inconsistent timezone parameters and references.
- Removed hardcoded participant creation and membership join dates.
- Reused shared participant identity generation.
- Aligned synthetic records with current participant and membership models.
- Added deterministic generation of all seven runtime data files.
- Added generation parameter validation.
- Separated dataset generation from persistence.
- Required an explicit isolated output directory.
- Protected normal runtime data and existing demonstration datasets.
- Added persistence failure cleanup.
- Updated CLI integration and command documentation.

#### Validation

- Targeted automated tests: 29 of 29 passed.
- Full automated regression suite: 373 of 373 passed.
- Integrated functional verification: 8 of 8 checkpoints passed.
- All previously outstanding demo data generator test errors resolved.

Functional verification confirmed deterministic generation,
runtime data protection, automatic lifecycle reconstruction,
correct leaderboard scoring, UI and CLI report agreement,
and idempotent reconciliation.

#### Deferred Work

- Developer-exclusive demonstration UI.
- Dedicated hosted demonstration environment.
- Exclusion of demo generation capabilities from customer
  production distributions.

#### Dataset Reset and Administrative State Integrity — Repair 04

- Extracted dataset reset behavior into a shared backend service.
- Added mandatory pre-reset backup creation.
- Preserved original runtime file contents and missing-file metadata.
- Added recovery handling for failed reset writes.
- Added explicit reporting of incomplete recovery.
- Relocated dataset reset to the developer CLI.
- Removed administrative UI reset controls and HTTP reset processing.
- Corrected reset event timestamps to use the configured gym timezone.
- Preserved application configuration and existing report exports.
- Made participant archive and restoration operations idempotent.
- Prevented redundant archival history events.
- Added regression coverage for archival integrity error handling.

Validation:

- Targeted automated tests: 42 of 42 passed.
- Full automated regression suite: 404 of 404 passed.
- Integrated functional verification: 12 of 12 checkpoints passed.

The reset workflow preserved all seven original runtime files
byte-for-byte before resetting the synthetic dataset.

No duplicate archival events were generated, and the reset event
remained visible through administrative history.

#### Historical Correction Precedence — Repair 05

- Established deterministic chronological correction precedence.
- Normalized correction timestamps to UTC before comparison.
- Preserved append-order precedence for identical creation instants.
- Excluded future corrections from historical report calculations.
- Added timezone and daylight saving time regression coverage.
- Verified that corrections preserve original submissions,
  participation status, and membership lifecycle behavior.

Validation:

- Targeted automated tests: 60/60 passed.
- Full automated test suite: 410/410 passed.
- Isolated functional verification: 10/10 passed.
- CLI and UI leaderboard reports verified as identical.

#### Cycle State and Operational Boundaries — Repair 06

- Introduced authoritative active-cycle selection.
- Added protection against multiple simultaneously active cycles.
- Centralized cycle creation and membership enrollment services.
- Enforced cycle and participant existence validation during enrollment.
- Rejected new enrollment in closed cycles.
- Preserved advance enrollment in planned cycles.
- Separated administrative enrollment choices from historical
  membership filters.
- Added dynamic minimum cycle creation years and start dates
  based on the configured gym timezone.
- Enforced cycle year, date-range, identifier, and overlap validation.
- Rejected future-dated CLI submissions before storage access.
- Preserved valid historical submissions and historical reporting.

Validation:

- Added 42 automated regression tests.
- Full automated test suite: 452/452 passed.
- Multiple-cycle functional verification: 14/14 passed.
- Historical, active, and multiple planned cycles verified within
  one accumulated dataset.
- CLI and UI leaderboard agreement verified.
- Ambiguous cycle integrity protection and recovery verified.

#### Chronological Administrative Display Integrity — Repair 07

- Introduced a shared UTC-normalized timestamp sorting helper.
- Corrected chronological submission, correction, and history ordering.
- Preserved full timestamp precision during sorting.
- Aligned identical correction timestamp ordering with correction
  append-order precedence.
- Preserved existing display formatting, filtering, and sorting options.
- Verified that administrative display operations do not modify
  persisted records.

Validation:

- New automated regression tests: 12/12 passed.
- Full automated test suite: 464/464 passed.
- Isolated functional verification: 12/12 passed.

#### Reporting and Audit Metadata Review

- Verified existing leaderboard CSV structure and deterministic ordering.
- Clarified report acceptance requirements.
- Documented submission source provenance.
- Confirmed automatic and administrative actor semantics.
- Documented participant identifier applicability for system events.
- Clarified current and deferred administrative history coverage.

No additional implementation changes were required.

#### Dependency Security Remediation

- Updated Werkzeug from version 3.1.6 to 3.1.9 to address
  Dependabot security alert #1.
- Resolved the reported Windows/NTFS `safe_join()` vulnerability
  that could cause a denial of service.
- Retained exact dependency version pinning to preserve
  reproducible development and acceptance-testing environments.
- No unrelated dependencies or application source code changed.

**Validation:**

- Dependency compatibility check passed.
- Full automated test suite: 464/464 passed.
- No regression failures introduced.

### Independent Audit Remediation — 2026-12-30

#### Inactive Score-Day Corrections — AUD-001

- Resolved the independent audit finding concerning accepted
  corrections that were excluded from inactive score-day totals.
- Added correction provenance to derived daily scoring.
- Distinguished historical membership eligibility from
  membership lifecycle state during leaderboard aggregation.
- Preserved zero-point treatment of uncorrected inactive days.
- Preserved participation status, correction history, and
  automatic reactivation behavior.
- Added eleven dedicated regression tests.

**Validation:**

- Targeted automated tests: 83/83 passed.
- Full automated test suite: 475/475 passed.
- Isolated functional verification: 19/19 checks passed.

#### Local Concurrent-Request Mitigation — AUD-002

- Configured the local Flask launcher for sequential HTTP
  request processing.
- Explicitly restricted the local listener to the loopback
  interface.
- Disabled interactive debugging and automatic source reloading.
- Added two application launcher regression tests.
- Documented operational safeguards for local acceptance
  testing.
- Retained permanent concurrency-safe persistence as a hosted
  transition requirement.

**Validation:**

- Targeted automated tests: 2/2 passed.
- Full automated test suite: 477/477 passed.
- Isolated functional verification: 20/20 checks passed.
- Seventy competing HTTP submission requests processed.
- Zero lost submissions and zero malformed JSON files.

### Documentation Consolidation — 2026-12-30

- Consolidated overlapping requirements, architecture, operations and interface documentation into dedicated references.
- Preserved historical decisions, audit records and acceptance evidence.
- No application behavior, runtime data, dependencies or automated tests changed.

### Membership Status Display Regression Coverage — AUD-004

- Added real-storage and Flask integration coverage for administrative
  membership status displays.
- Reconstructed historical v1.2 participation behavior across seven
  evaluation checkpoints.
- Verified that deliberately reversed membership labels are detected
  by the regression suite.
- Full automated test suite: 481/481 passed.
- No production code changes required.

### Runtime Configuration and Timezone Consistency — AUD-005

- Centralized runtime configuration resolution and timezone validation.
- Removed implicit UTC fallback and rejected invalid configuration.
- Preserved CLI help access without private configuration.
- Added timezone and gym-local time visibility to the admin dashboard
  and participant submission page.
- Removed automated test dependencies on private configuration.
- Full automated test suite: 490/490 passed in both the normal
  repository and an isolated environment without private configuration.

### Submission Persistence and Response Integrity — AUD-006

- Separated confirmed submission persistence from subsequent
  lifecycle reconciliation outcomes.
- Preserved successful UI and CLI submission feedback when
  post-persistence reconciliation fails.
- Added regression coverage for persistent and partial storage
  failures, duplicate prevention, and lifecycle recovery.
- Full automated test suite: 496/496 passed.
- Isolated functional verification confirmed zero lost or duplicate
  submissions.

#### AUD-007 — Archive State Integrity Recovery

- Added developer-only archive state recovery with verified
  historical evidence, explicit confirmation, and pre-repair backups.
- Verified recovery from interrupted archive and restoration
  operations without modifying historical events or losing submissions.
- Added 22 regression tests; full suite passed 518/518.
- Deferred permanent transactional prevention to the hosted transition.

#### AUD-008 — Archived Participant Backend Restrictions

- Enforced archived participant restrictions within shared correction
  and manual membership lifecycle services.
- Rejected operations involving nonexistent participant records.
- Verified backend rejection through direct HTTP and CLI interactions.
- Confirmed normal operational eligibility following restoration.
- Added 14 regression tests; full suite passed 532/532.

#### AUD-009 — Historical Reporting Integrity

- Preserved archived participants in completed-cycle reports while
  retaining active-cycle operational exclusions.
- Maintained independent inactive-membership filtering.
- Restored archived participant visibility in administrative
  history filters.
- Verified identical historical exports before archival, after
  archival, and after restoration.
- Added 14 regression tests; full suite passed 546/546.

#### Centralized Cycle Authority — AUD-012

- Enforced shared single-active-cycle authority across lifecycle
  reconciliation, manual membership lifecycle changes, reporting,
  and CLI submission processing.
- Prevented backdated submissions from bypassing current cycle
  integrity safeguards.
- Preserved normal historical reporting and operation when cycle
  authority is unambiguous.
- Added eight regression tests.
- Full automated test suite: 554/554 passed.
- Integrated functional verification: passed.

#### Form Behavior and Validation Consistency — AUD-014

- Aligned correction form validation with backend scoring and
  historical eligibility rules.
- Prevented invalid score-day selections from enabling corrections.
- Disabled submissions during closed scoring windows and displayed
  the next opening time.
- Added eleven automated regression tests.
- Full automated test suite: 565/565 passed.
- Integrated functional verification and visual browser smoke test:
  passed.

#### Shared Participant Creation Integrity — AUD-015

- Centralized CLI and UI participant creation and validation.
- Standardized persisted participant records with an explicit
  initial archival state.
- Added duplicate-name protection covering current, archived
  and legacy participants.
- Added administrator guidance for distinguishing participants
  with identical first and last names using middle initials
  or other distinguishing names.
- Preserved collision-safe IDs and existing historical records.
- Added 11 automated regression tests.
- Full automated test suite: 576/576 passed.
- Isolated functional verification: passed.

#### Legacy Code and Test Cleanup — AUD-021

- Removed unused lifecycle detection, membership storage,
  timestamp validation and participant model implementations.
- Retained shared lifecycle processing and current scoring behavior.
- Removed 12 obsolete automated tests and one duplicated source
  file containing no tests.
- Reduced application and test source by 594 net lines.
- Targeted regression suite: 105/105 passed.
- Full automated test suite: 564/564 passed.
- Application smoke test: 11/11 routes passed.
- Deferred remaining leaderboard reactivation redundancy to the
  hosted-transition architecture review.

## [1.1.0-dev] — 2026-04-09

### Status

Post-alpha repair and stabilization build preparing for the next 7-day local QA cycle.

### Included Work

#### Alpha Repair Coverage

- Added live UI regression coverage for alpha-discovered failures
- Added UI/config/runtime helper test coverage
- Expanded service-level validation for submissions/admin visibility behavior

#### Correctness Repairs

- Reject invalid-window submissions before write
- Reject corrections for non-members of the relevant cycle
- Filter correction participant choices by score day / relevant cycle
- Exclude archived participants from normal leaderboard export paths
- Export leaderboard report with display names only
- Limit active-cycle leaderboard reporting to elapsed days only
- Repair membership timeline inactive-state handling
- Repair same-day inactive/reactivate ordering behavior
- Restore correct leaderboard reactivation scoring behavior

#### Admin Visibility and Auditability

- Expose score day in admin submissions service
- Show score day on admin submissions page
- Improve submission timestamp sorting support
- Show recorded submit timestamp after successful participant submission
- Add corrections page score-day filter flow

#### Configuration and Production-readiness Groundwork

- Add config-driven challenge name support
- Add config-driven gym name support
- Add config-driven admin name support
- Add config-driven gym timezone support
- Add instance-config loading in the Flask app factory
- Add shared runtime config helpers for non-Flask code
- Remove hardcoded runtime timezone usage from UI and runtime code
- Remove hardcoded admin name usage from runtime code
- Standardize imports on `src...` package paths
- Add environment-over-instance precedence for `SECRET_KEY`

#### Current Release Direction

- Continue local validation first
- Complete documentation/configuration alignment
- Run next 7-day local QA cycle
- Prepare hosted deployment only after QA passes

## [1.0.0] — Alpha baseline

### Status

Initial CLI + local Flask UI build used for the first full alpha / acceptance trial.

### Notes

- Preserved as the pre-repair baseline
- Multiple issues were discovered during alpha and are being addressed in v1.1
