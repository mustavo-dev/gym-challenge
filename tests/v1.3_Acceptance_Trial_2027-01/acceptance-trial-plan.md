# Gym Challenge v1.3 — 14-day local acceptance trial

**Trial ID:** AT-2027-01 | **Owner/tester:** Mustavo | **Timezone:** Europe/Berlin (CET in January)
**Score days:** 2027-01-03 through 2027-01-16 inclusive. Final window closes 2027-01-17 at 12:00.
**Release candidate:** 1.3.0-rc.1 | **Independently audited baseline:** a737eb0 (564 tests). Owner-approved follow-up tests and archived-day correction repair passed 581 tests on Pop Box. Record the final frozen commit: __________
**Disposition:** Prepared, not executed or approved for release.

## Scope and gate

Verify the repaired local UI-first application with fictional participants and real elapsed score days, including two inactivity/reactivation sequences, daily scoring, corrections, archive/restore, independent leaderboard comparisons, historical preservation and a device handover. This trial does not certify public hosting, authentication, concurrent CLI/UI writes, transactional storage, production security, or independent scheduling. Hosted transition requires a passed local trial, disposition of discrepancies and explicit owner authorization.

Keep the prior seven-day trial evidence unchanged. Do not edit source, dependencies, configuration semantics, or test expectations to make an ongoing observation pass. Document defects without correcting them mid-trial. A necessary code or scoring-rule change invalidates this frozen-build trial; preserve its evidence and restart on a new validated build and suitable cycle.

## Day 0 — preparation and preflight (by Jan 3 before 20:00)

- Review Claude's follow-up audit and disposition local blockers. Freeze the exact final Git commit; record the full SHA, branch/tag, Python version, dependency lock/installed versions, gym timezone and owner/tester in the evidence checklist. Run the full suite and `git diff --check`; require a clean source tree and all remaining tests passing. The synthetic handover and archive recovery rehearsals passed on the earlier build; record their references, and verify the final build on the receiving device before live handover.
- Keep actual evidence, runtime JSON, backups and private instance configuration outside the public Git repository. Retain blank templates in Git. Never include SECRET_KEY, actual config.py, or a live backup in a public commit or audit upload.
- Stop the UI and any other writers. Back up the existing synthetic dataset privately. Reset the synthetic trial dataset before creating the cycle, even if it appears empty. Consult docs/cli-reference.md and `python -m src.main system --help` for the developer-only reset command and its help; use explicit RESET confirmation and a new external backup directory. Verify the pre-reset backup is complete and the new dataset is empty of old cycles, participants, memberships, submissions, corrections and membership events (one reset audit event is expected). Verify all seven JSON files exist and are readable. Do not reset from UI, manually delete files, or reset during the trial.
- Verify the effective Flask SECRET_KEY is a nonblank explicitly configured value without printing it (environment takes precedence over private instance config). On the admin Cycles page select year 2027 explicitly, then create Winter 2027, ID winter27, start Jan 3, end Jan 16. Confirm planned state before opening. If winter27 exists, stop and inspect; do not overwrite or create an overlapping cycle under a different name. Recovery options: a confirmed developer reset with backup before a new trial, or a nonoverlapping future window and unused ID (e.g., spring27). A fallback date window requires revised dated materials and an explicit restart decision.
- Create fictional participants in the table below through the UI. Try a duplicate Jordan A. Reed and confirm rejection/no new row. Enroll P1–P5 only in winter27; reject a duplicate enrollment if attempted. Keep P6 unarchived but unenrolled. Record actual generated IDs; never infer an ID from the name. Verify all five planned memberships exist, no premature inactivity, no submissions or corrections. Confirm that the planned cycle cannot generate a leaderboard; do not expect a pre-opening CSV.
- Confirm the participant page displays gym-local time/timezone and disables submissions when closed. Confirm the Corrections form will not enable a future/uncompleted day. Record baseline screenshots and a private snapshot. With the UI stopped, use `python -m src.main cycle show --cycle-id winter27` to inspect cycle window and timezone, then restart the local UI using the normal supported launcher.
- Use one active local server only; no alternate instance writing to the dataset. Do not run CLI operations while the UI is in use. Do not alter OS clock or use backdated submissions for ordinary acceptance observations.

## Participants

| Code | First Name | Last Name | Enroll? | Role |
|---|---|---|---|---|
| P1 | Jordan A. | Reed | Yes | +3 on all 14 score days |
| P2 | Jordan B. | Reed | Yes | +1 every day, correct Day 3 twice after closure |
| P3 | Casey | Morgan | Yes | Archive/restore exemptions and reset of missed streak |
| P4 | Riley | Shaw | Yes | Valid -3 every day; never automatically inactive |
| P5 | Taylor | Quinn | Yes | Two inactivity/reactivation sequences and inactive-day correction |
| P6 | Avery | Lane | No | Non-member exclusion throughout |

All names and point values are synthetic. Before each submission select the intended distinct display name. P1 and P2 test name disambiguation without decoding IDs.

## Daily operating rhythm

Each score day opens at 20:00 and closes at noon the next calendar day (11:59 is still in the window). Prefer a consistent evening submission time such as 20:15; permitted next-morning submissions still apply to the previous score day. Record the actual timestamps. On selected days use a different allowed time when practical, without changing the system clock.

After each close (ideally 12:05–19:00 gym time, before opening the next score day), open the participant/membership/admin pages so normal on-access reconciliation can run. Complete any after-close corrections specified below **before** recording that score day's final daily comparison. Inspect Memberships, export default and include-inactive leaderboards, and compare the latter with the workbook. Default must omit inactive members; both active-cycle reports must omit archived participants. Report columns are Rank, Participant ID, Display Name, Total Points. Compare default roster and Memberships status labels in the workbook’s Roster and status sheet; check default totals against corresponding inclusive rows. Save CSVs under distinct names, screenshots, actual results, defects and a daily snapshot (see checklist). A valid score of -3 is a submission, not a missed-day penalty. Pending days must not be penalized before close.

The table lists deliberate UI inputs. Dash means no submission, not an entered zero. P3 is archived for the whole of Days 7 and 8. P6 never submits and is never enrolled. A chosen negative test must not write a new row.

| Day | Opens 20:00 | Closes 12:00 next day | P1 | P2 | P3 | P4 | P5 | Special actions |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 1 | Jan 3 | Jan 4 | 3 | 1 | 2 | -3 | — | Observe first-window leaderboard with no premature penalties; submit P1 on Jan 4 around 09:00 before noon, then attempt duplicate and reject. Verify the accepted submission belongs to Day 1. |
| 2 | Jan 4 | Jan 5 | 3 | 1 | 2 | -3 | — | Check closed-window controls before opening; confirm P6 absent. |
| 3 | Jan 5 | Jan 6 | 3 | 1 | 2 | -3 | — | Attempt correction before closure (disabled/rejected). After closure, on Jan 6, correct P2 Day 3 to +5 then +4; history retains both. P2 totals: 3 before, 7 after first, 6 after replacement. |
| 4 | Jan 6 | Jan 7 | 3 | 1 | 2 | -3 | — | After noon Jan 7 verify four P5 misses: -12, inactivity effective Day 5; exclude P5 from default, include in inclusive report. |
| 5 | Jan 7 | Jan 8 | 3 | 1 | — | -3 | — | After closure Jan 8, BEFORE correction, export inclusive CSV: P5 must be -12 (-15 is a FAIL). Save separately and record the workbook checkpoint. Then correct P5 Day 5 to +2. Total -10; still inactive, no reactivation or streak reset. |
| 6 | Jan 8 | Jan 9 | 3 | 1 | — | -3 | 4 | P5 valid submission reactivates same score day; total -6. P3 now has two misses. After Day 6 checkpoint, archive P3 before Day 7 opens. |
| 7 | Jan 9 | Jan 10 | 3 | 1 | Archived | -3 | — | P3 absent from submit form, operational dropdowns and both active-cycle reports; earlier submissions remain in history. No penalty for P3; preserve earlier records. |
| 8 | Jan 10 | Jan 11 | 3 | 1 | Archived | -3 | — | After Day 8 checkpoint, restore P3 before Day 9 opens; original ID and history preserved. Attempt a +5 correction to P3 for Day 7 (Jan 9): reject, with no new correction or scoring change. No premature reactivation event. |
| 9 | Jan 11 | Jan 12 | 3 | 1 | — | -3 | — | P3 misses first day since restore, is still active. P5 third missed day since Day 6. |
| 10 | Jan 12 | Jan 13 | 3 | 1 | — | -3 | — | P5 fourth miss since return; after close -18, inactivity effective Day 11. P3 has two new misses, remains active because restoration reset streak. |
| 11 | Jan 13 | Jan 14 | 3 | 1 | 2 | -3 | 5 | At/after noon confirm second P5 inactivity before submitting at 20:00 or later; valid submission reactivates that day, total -13. Prepare handover. |
| 12 | Jan 14 | Jan 15 | 3 | 1 | 2 | -3 | 2 | FIREBALLSLAB operation after verified handover. Capture evidence of matching state, no duplication. |
| 13 | Jan 15 | Jan 16 | 3 | 1 | 2 | -3 | — | P5 first subsequent miss; remains active. |
| 14 | Jan 16 | Jan 17 | 3 | 1 | 2 | -3 | — | Final scoring window closes Jan 17 noon. P5 second miss only, no third automatic inactivity. |

Archive P3 on Jan 9 after the noon checkpoint and before 20:00; restore on Jan 11 after the noon checkpoint and before 20:00. The respective absolute scoring cutoffs are Jan 10 and Jan 12 at 12:00 exclusive; actions after the planned 20:00 deadline are deviations even if still before cutoff. Record actual timestamps. After restoration, attempt the archived-day correction via the normal UI; a backend rejection or unavailable eligible choice is expected, with no new record. Compare the correction count and unchanged score. P3 archive actions occur after the respective daily checkpoints; do not interpret absence as zero total. On Days 7–8 the hidden underlying total is +2. After restoration it becomes visible again. Do not restore P3 early to make a report match.

## Negative and boundary checks

- During the closed gap (12:00–20:00) validate disabled submission controls; before the first window and after the final window verify no active submission is possible. Do not attempt a network bypass in the normal user trial. Automated regression tests cover crafted POST and exact boundaries.
- Verify P1/P2 separately appear and submissions use intended participant IDs. Duplicate daily submissions do not persist. No -4/+6 points available in the dropdown; intended valid range -3..+5. For corrections, try -4, +6 and a fractional value in safe UI; browser/server must reject without a new history entry. Test only a completed eligible score day for value bounds. A correction for a non-member, archived participant or future date must not offer an eligible choice.
- Complete the required Day 1 next-morning submission before noon on Jan 4, and record that score day is the prior date. Exact 20:00, midnight and noon boundaries are covered by automated tests and can be observed if practical; do not change clocks or jeopardize the live trial to hit a second precisely.
- Test restarting the UI after a daily backup; verify no extra events/records and catch-up when normal access resumes. A five-day shutdown is not scheduled because it conflicts with day-by-day UI acceptance. Rehearse multi-day catch-up in a disposable dataset before trial or rely on recorded regression coverage; the live result must not falsely claim a five-day outage test.
- Use a separate disposable dataset for deliberate recovery failures, overlapping cycles, backup/reset, and concurrent tests. Never corrupt the live acceptance dataset just to demonstrate a protection.

## Tester deviations and operating safeguards

If you miss a submission or mistype a score, record intended and actual input/timestamp and the deviation **before** viewing the resulting report. Preserve the original plan/workbook; update only a separately named private working copy based on actual inputs and the approved scoring rules. Recalculate subsequent days if inactivity, eligibility or corrections are affected. Never silently replace expected values with observed program output. Assess whether the critical scenario can still be exercised; if not, mark incomplete or restart the trial by owner decision. Do not use unplanned corrections just to force the planned totals.

If the browser pauses, wait at least 10 seconds; avoid last-minute submissions near noon. Check normal UI response and history before retrying; do not assume a delayed request failed. Keep private terminal logs and verify lifecycle events in the stopped-server JSON snapshot, not the admin History page. After laptop wake, compare gym-local time to a trusted clock/phone before entering scores. Stop if inconsistent.

## Independent expected final result

The workbook uses prescribed actions and simple cumulative sums, not program exports, to calculate expected totals. At final closure, both leaderboard variants should contain P1–P5 in descending order below, because all are restored/active. P6 is absent.

| Rank | Code | Expected total | Arithmetic |
|---:|---|---:|---|
| 1 | P1 | 42 | 14 × 3 |
| 2 | P2 | 17 | 13 × 1 + 4 (Day 3 replacement) |
| 3 | P3 | 4 | 8 valid × 2 − 4 missed × 3; 2 exempt days |
| 4 | P5 | -17 | 10 missed × -3 + 2 inactive-day correction + 4 + 5 + 2 |
| 5 | P4 | -42 | 14 valid × -3 |

Expected final counts, excluding a pre-existing reset event: 53 accepted submissions (14+14+8+14+3), 3 correction records, 4 automatic membership events for P5 (auto_inactive Day 5, auto_reactivate_submission Day 6, auto_inactive Day 11, auto_reactivate_submission Day 11), 2 archival system events for P3. No rejected operation persists data. No other automatic membership events expected. Confirm event timestamps and effective dates separately. Compare both default and inactive-inclusive reports and preserve Participant IDs. Compare CLI output to UI at a stable closed checkpoint with UI stopped, before next window opens; compare actual CSV contents (and timestamps/cutoffs if relevant), not paths or mtime.

## Final gate (Jan 17 after noon)

- Verify closed cycle, last window rejected, final historical leaderboard, final membership state and event history; no outside-cycle penalties or future transitions. Save screenshots, both CSVs and full private snapshot. Verify final expected counts/totals and all records/IDs.
- Optional historical-preservation check after final report: archive P1 via UI, then regenerate both closed-cycle CSVs. They must be unchanged; restore P1 and reconfirm. This adds two system events AFTER the primary final-count checkpoint; label evidence separately. No historical score or membership record changes.
- Record all deviations, actuals, screenshots and checksums in the evidence checklist, workbook and defect log. Gate = PASS only if the required live steps, five score totals, cycle/report boundaries, duplicated lifecycle sequence, inactive-day corrections (including Day 5 pre-correction evidence), archive/restore and rejected archived-day correction, handover and historical integrity are verified, with no unresolved correctness or integrity failures. A missing/skipped required check is not a pass; document and determine whether a new trial is required. A cosmetic discrepancy that does not affect correctness may be deferred explicitly by the owner. Do not declare hosted readiness until owner signs off.
