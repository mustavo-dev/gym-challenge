# Gym Challenge AT-2027-01 — Daily evidence and decision log

Use a private working copy. Blank fields are intentionally unverified. A checkbox records observation, not merely intent. Record local timestamps in Europe/Berlin with offset (+01:00 in January); keep original CSV exports, do not overwrite them when running additional reports. See acceptance-trial-plan.md for actions and expected totals and manual-verification.ods for the independent scoring comparison.

## Baseline (Day 0)
- Full frozen Git commit: __________
- Python version / dependency snapshot path: __________
- Full suite count and result: __________
- Follow-up audit and blocker disposition: __________
- Cycle ID, actual window start/end, timezone: __________
- Pop Box host / FIREBALLSLAB host / source-of-truth designation: __________
- Private pre-reset backup path and verification: __________
- Rehearsal evidence (archive recovery, portable handover, catch-up if tested): __________
- [ ] Source clean; final commit pinned, no code changes after trial starts
- [ ] Six participants created; five enrolled; P6 not enrolled; duplicate-name/enrollment rejection
- [ ] Planned cycle and closed-window behavior verified, no premature scoring or lifecycle events
- [ ] Screenshots: dashboard/config display (check for private values), participant list, cycle and memberships, participant closed page
- [ ] Original seven runtime files readable, baseline snapshot saved; private config remains outside evidence/public Git
- [ ] Workbook blank actuals; expected score schedule read and understood
- Participant ID mapping:
  - P1: __________
  - P2: __________
  - P3: __________
  - P4: __________
  - P5: __________
  - P6: __________

## Daily evidence convention

Private root example: ~/gym-challenge-trials/AT-2027-01 (not inside public repository). Create Day-00 through Day-14 and Final folders. Use each Day-NN for submissions and after-close checkpoint of that score day, even when the clock date is the next day. Store screenshots and exports separately: e.g. Day-05/leaderboard-default.csv, leaderboard-inclusive.csv, membership.png, correction-history.png, submissions.png, runtime/. Save both variants after specified corrections and BEFORE the next day's archive/restore action. Save special before/after CSVs under different names. Store a separate evidence note if timing differs.

At each day close, before opening next day:
- [ ] Scheduled UI submissions attempted/accepted, deliberately missed ones unsubmitted; no unexpected writes. Actual timestamps and selected IDs noted.
- [ ] Verify status / eligibility and new history including automatic events, compare default and inclusive report with expected roster and totals; type actual inclusive totals in the workbook (ABSENT for absent participant).
- [ ] Capture membership page, submission list and both report CSVs; capture special corrections, archive/restoration, rejection feedback and time/window evidence when scheduled.
- [ ] Stop UI; verify no other writer; copy all seven runtime JSON files to that day's private snapshot, produce SHA-256 manifest, validate JSON. Restart UI only if needed for the next action. For report parity checks, run CLI report during same stable checkpoint with UI stopped, copy export separately; compare file bytes and record differences.
- [ ] Log planned vs actual timing, status, defects, deviations and any unavailable evidence. No ad hoc repair.

Example daily snapshot (run from repo root with UI stopped, set D to the score-day number being verified, do NOT reuse the directory if it already exists):
```bash
(
  set -euo pipefail
  umask 077
  D=01
  DEST="$HOME/gym-challenge-trials/AT-2027-01/Day-$D/runtime"
  test ! -e "$DEST" || { echo "Snapshot exists; use a new labeled path"; exit 1; }
  mkdir -p "$DEST"
  for name in cycles participants memberships submissions corrections membership_events system_events; do
    cp -p "data/$name.json" "$DEST/"
    python -m json.tool "$DEST/$name.json" >/dev/null
  done
  (cd "$DEST" && sha256sum *.json > SHA256SUMS && sha256sum -c SHA256SUMS)
  git rev-parse HEAD > "$DEST/commit.txt"
)
```
Use git status and dates in the daily log. Never include config.py in public evidence. Keep a separate secure copy of private configuration for recovery and handover only. Reuse the same folder structure on the laptop.

## Daily log
Complete each row after the score day's final checkpoint; date is closure date, not opening. "N/A" needs explanation; blank means still pending.

| Day | Closes at noon | Machine | Scores & statuses checked | Both CSVs saved | Snapshot hash verified | Special check evidence / defect ID | Outcome (Pass/Fail/Pending) |
|---:|---|---|---|---|---|---|---|
| 1 | Jan 4 | | | | | First window / duplicate | |
| 2 | Jan 5 | | | | | Closed interval / P6 | |
| 3 | Jan 6 | | | | | Correction early rejection, 5 then 4 | |
| 4 | Jan 7 | | | | | P5 -12, first auto-inactive | |
| 5 | Jan 8 | | | | | P5 correction +2, remains inactive | |
| 6 | Jan 9 | | | | | P5 reactivation, archive P3 after checkpoint | |
| 7 | Jan 10 | | | | | P3 archived, omitted | |
| 8 | Jan 11 | | | | | P3 archived, restore after checkpoint | |
| 9 | Jan 12 | | | | | P3 remains active | |
| 10 | Jan 13 | | | | | P5 second inactivity | |
| 11 | Jan 14 | | | | | P5 same-day return; handover | |
| 12 | Jan 15 | | | | | Laptop continuity | |
| 13 | Jan 16 | | | | | P5 still active | |
| 14 | Jan 17 | | | | | Final closure and historical report | |

### Additional verification
- [ ] Valid negative submission (-3) did not contribute to an inactivity streak.
- [ ] P5 default absent when inactive, inclusive shows corrected total; present after each reactivation.
- [ ] P3 both reports omit during archive and preserve historical points upon restoration.
- [ ] P6 excluded throughout; no correction or submission persisted.
- [ ] UI/CLI report parity recorded at stable checkpoint (at least Day 5 after correction and final closure); record cutoff, files, comparison.
- [ ] Next-morning submission correctly attributed to previous score day (if performed); note actual time or reason not performed. Exact boundaries protected in automated suite; do not mark unperformed observations as pass.
- [ ] Final closed-cycle report and optional post-close archive/restore comparison (label separately).
- [ ] Handover verification sheet in device-transfer-procedure.md complete.

## Defect log
Record and preserve evidence BEFORE reattempting or changing anything. If a check fails, record the observed result, expected result, score day and exact timestamp, input, device, frozen SHA, relevant logs, backup/evidence references, reproducibility and severity. Separate program defect, environment/operations issue, and deviation from plan. A functional correctness/integrity blocker cannot be waived as cosmetic.

| ID | Timestamp & score day | Device | Expected | Actual | Evidence | Severity / category | Disposition |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Completion record
- Final expected: P1 42, P2 17, P3 4, P5 -17, P4 -42; P6 absent.
- Actual final inclusive/default totals and rank: __________
- Submission count expected 53; actual: __________
- Correction count expected 3; actual: __________
- Automatic lifecycle events expected 4 (P5 only); actual: __________
- Trial archival actions expected 2 before optional final archive/restore; actual: __________
- Source/final commit unchanged: __________
- Unresolved failures / waived cosmetic findings (with rationale): __________
- Required checks skipped or missing, disposition: __________
- Final private backup path/hash verification: __________
- Trial outcome (PASS / FAIL / INCOMPLETE): __________
- Owner signature/date: __________

The owner makes the local acceptance decision. Do not infer production or hosted readiness from a passing local trial.
