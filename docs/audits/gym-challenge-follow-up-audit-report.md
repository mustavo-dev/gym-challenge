# Gym Challenge v1.3: Independent Follow-Up Audit

- **Audited build:** version `1.3.0-dev`, commit `a737eb0c632e5939914515f9a3a788b26a0896af`
- **Compared with:** version `1.2.0-dev`, commit `8834464`
- **Audit date:** 31 December 2026
- **Determination:** **CONDITIONALLY READY FOR LOCAL ACCEPTANCE TRIAL.** Both conditions are changes to the trial procedure. No code change is required.

---

## Executive Summary

**The software is ready to freeze as it stands.** I rebuilt the scoring rules from `docs/requirements.md` in a separate program and compared it with the application:

- 71,439 leaderboard totals from 12,500 random cycles: no differences.
- 10,850 reports from 600 simulated cycles run through the real web pages and command line: no differences.
- The full 14-day trial plan: all 28 daily reports match, and your planned final totals are correct.

**The approved repairs hold up.** Of the 13 findings you chose to address, 10 are resolved. The other three are partly resolved: AUD-002 by design, AUD-003 because of gaps in the trial plan, and AUD-012 because of one low-risk command-line gap.

**The trial plan has one important blind spot.** I planted the defect that failed your v1.0 and v1.1 trials (inactive members still losing 3 points a day) into a copy of the application and ran your 14-day plan on it. Every planned daily check passed. The only day P5 spends inactive is also the day you correct, and the correction hides the error. One extra export on 8 January closes the gap.

**The other new findings are small.** None affects scoring or stored data on a path the trial uses.

| ID | Severity | New finding | Type | Blocks trial? |
|---|---|---|---|---|
| FU-001 | Medium | Planned checks cannot detect the v1.0/v1.1 scoring defect | Verified plan gap | **Condition 1** |
| FU-002 | Medium | Daily snapshot script fails until all seven data files exist | Verified procedure defect | **Condition 2** |
| FU-003 | Low | Workbook can show 14 of 14 matched while v1.2 defects are present | Verified plan gap | No |
| FU-004 | Low | No rule for tester mistakes, and no deadline for the P3 archive steps | Verified plan gap | No |
| FU-005 | Low | An idle browser connection freezes the application for about 8 seconds | Verified **regression** from AUD-002 | No |
| FU-006 | Low | CLI corrections ignore the "two active cycles" safeguard | Verified defect | No |
| FU-007 | Low | Plan asks you to verify lifecycle events, but no screen shows them | Verified plan gap | No |
| FU-008 | Low | A blank `SECRET_KEY` saves a score, then shows a server error | Verified defect, not new | No |
| FU-009 | Info | Five planted faults were not caught by the test suite | Verified test gap | No |
| FU-010 | Info | Small documentation errors, including a schedule table that does not render | Verified | No |

**Severity scale** (same as the original audit)

- **High:** can lose data, or give a wrong or unexplained score.
- **Medium:** breaks a documented rule or required step on a supported path, or is hard to recover from.
- **Low:** minor, or needs unusual conditions.

---

## Acceptance Readiness Determination

# CONDITIONALLY READY FOR LOCAL ACCEPTANCE TRIAL

### Conditions

1. **Before 8 January:** add a check to the plan. After the Day 5 window closes, export the inactive-inclusive report **before** correcting P5. P5 must show **−12**. A result of −15 means the old defect is back. (FU-001)
2. **On Day 0:** make sure all seven JSON files exist before the first snapshot. Running the documented `reset-dataset` command does this. (FU-002)

### Why not NOT READY

I found no defect in scoring, lifecycle, archiving, corrections or reporting on any path the trial uses.

### Why not READY

The trial exists to show that earlier failures are gone. As written, it could pass without testing the failure that stopped two of your three previous trials. The fix is one line, so it should not delay a 3 January start.

### What this does not mean

- The application has **not** passed its real-time trial.
- It is **not** ready for hosting or customers.

---

## Original Finding Disposition

### Approved repairs

| ID | Original issue | Repair | What I observed | Outcome | Remaining limitation |
|---|---|---|---|---|---|
| **AUD-001** | Inactive-day corrections were confirmed, then ignored | Corrected points now count on eligible inactive days | From −12: +5 gave −7, 0 gave −12, −3 gave −15, then +2 gave −10. The member stayed inactive, no events were created, and missed-day streaks were not reset. Corrections for open, future or pre-membership days were refused. | **Resolved** | A correction typed by hand into the JSON for a day still open would count early. No screen or command can create one (AUD-016). |
| **AUD-002** | Overlapping requests lost scores or corrupted files | Server handles one request at a time | 800 overlapping requests to the real `run_ui.py`: 400 valid scores all stored, 400 duplicates refused, no damaged files. A threaded control run corrupted `submissions.json`. | **Partially resolved, as approved** | Does not protect against CLI use while the UI runs. Introduces FU-005. |
| **AUD-003** | No 14-day plan | New plan, workbook, checklist, transfer procedure and rehearsal scripts | Every expected daily total, count and event is correct. | **Partially resolved** | FU-001 to FU-004, FU-007 |
| **AUD-004** | No test of the Memberships page status label | Four tests using real pages and files | Swapping the labels now fails the suite. 15,796 displayed labels matched my model. My replay of the v1.2 trial matched your v1.2 spreadsheet on all 7 days. | **Resolved** | None |
| **AUD-005** | Wrong or missing timezone was silent | Startup requires a valid timezone, and it is shown on screen | Missing, blank, misspelled and malformed settings all stop the UI and CLI with a clear message. `--help` still works. CLI output is the same from another folder. | **Resolved** | A valid but wrong timezone is still accepted. The example file uses New York, so check the displayed value. |
| **AUD-006** | A saved score could be reported as an error | Saving and lifecycle processing are reported separately | A failed save is never reported as success. After a save, three kinds of simulated lifecycle failure all told the user the score was recorded. Retrying created no duplicate. | **Resolved** | One configuration mistake still triggers it (FU-008). |
| **AUD-007** | An interrupted archive blocked the whole cycle | CLI repair command | I interrupted an archive and a restore. Nine other operations were blocked without writing anything. Repair refused wrong confirmations and unknown, outdated, future or mismatched events. It backed up every file, changed only the flag, and did nothing when repeated. No web route exposes it. | **Resolved locally** | Prevention needs a database. |
| **AUD-008** | Archived participants could still be changed | Checked in the shared services | Nine operations through both interfaces were refused twice each, with nothing written. After restoration, eligible operations worked and history was unchanged. | **Resolved** | None |
| **AUD-009** | Archiving removed people from closed-cycle results | Closed cycles keep everyone | Closed reports were byte-identical before archiving the winner, after archiving, and after restoring, in both interfaces. Active reports still hide archived people. | **Resolved** | If a participant record were deleted, the score stays but the name becomes the ID. Keep that in mind when you build deletion. |
| **AUD-012** | Reports and CLI ignored two active cycles | Check moved into shared services | With two active cycles, 12 of 13 operations refused and wrote nothing. No export was created. With no active cycle, pages and historical reports worked. | **Partially resolved** | CLI corrections are not covered (FU-006). |
| **AUD-014** | Forms did not match server rules | Limits, disabled controls and messages added | Limits are −3 to 5. Controls are disabled when closed and show the next opening. Fourteen invalid point values sent directly to the server were refused. | **Resolved** | None |
| **AUD-015** | CLI and UI created different records | One shared service | Identical fields from both. Duplicates were refused regardless of case or spacing, including archived and older records. IDs stayed unique, even for `Smith-John, A` and `Smith, John A`. | **Resolved** | `Jordan A` and `Jordan A.` count as different names. So do two different Unicode encodings of `José`. |
| **AUD-021** | Unused code with its own tests | Removed | No remaining references in code, tests or current documents. Everything imports and runs. My scoring comparison would have exposed any lost behavior. | **Resolved** | Three unused imports and one unused function (`parse_date`) remain. They are harmless. |

### Deferred findings

I confirmed each of these is still present, and each deferral is reasonable for local use.

| ID | Issue | Outcome |
|---|---|---|
| AUD-010 | No login or protection against forged requests | **Appropriately deferred** |
| AUD-011 | Production secrets and settings. The debugger is now off, which is an improvement. | **Appropriately deferred** |
| AUD-013 | Manual deactivation can report success and do nothing | **Appropriately deferred** (CLI only, not used in the trial) |
| AUD-016 | Stored records are not checked when loaded | **Appropriately deferred** |
| AUD-017 | Damaged files show raw server errors on admin pages | **Appropriately deferred** |
| AUD-018 | Names can become spreadsheet formulas | **Appropriately deferred** |
| AUD-019 | Both CLI report types use one filename | **Appropriately deferred** (the plan tells you to copy each export) |
| AUD-020 | `run.sh` fails on a fresh checkout until requirements are installed | **Appropriately deferred** |

---

## Independent Test Results

### Environment

- Linux container with clean virtual environments on Python **3.10.20**, **3.12.3** and **3.13.18**.
- Real Google Chrome (the "for Testing" build, version 159) for browser checks.
- Disposable copies and synthetic data only. All 237 supplied files were unchanged by SHA-256 at the end.

### Your reported results

| Your result | My status |
|---|---|
| 564 of 564 tests pass | **Reproduced** on all three Python versions. Also on 8 simulated dates from 3 January 2027 to February 2028, and with a real configuration and data files present, which the tests left untouched. |
| Clean install and pinned dependencies | **Reproduced.** 7 of 7 pins match. `pip-audit` found no known vulnerabilities. |
| Routes and CLI start | **Reproduced.** The app defines the same 11 routes, plus static files. |
| Accelerated rehearsal, 28 leaderboard comparisons | **Reproduced** with your script, and again with my own runner. |
| Cross-device rehearsal | **Simulated only**, between two isolated copies on one machine (3.10.20 to 3.12.3). |
| Physical USB transfer | **Reviewed only.** I cannot perform this. |

Commands: `./scripts/run.sh test`, `aud-003-rehearsal.sh`, `aud-003-handover-v2.sh source` and `receive`, and `verify-runtime-dependencies.py`.

### My own tests

| Test | Result |
|---|---|
| Separate scoring model vs application: 12,500 cycles in 9 timezones, including clock changes, late joins, departures, archives, manual events and 73,152 corrections | 71,439 totals, 43,738 active/inactive states and 43,831 event histories. **0 differences** |
| Random operator behavior through real pages and CLI: 600 cycles, 46,196 submission attempts, 3,608 correction attempts | 10,850 reports, 15,796 status labels and 4,168 UI/CLI file comparisons. **0 differences.** Every accept or reject decision matched my model. |
| 14-day plan through real pages, mixing evening and next-morning entries | 28 of 28 reports and all status labels correct. 53 submissions, 3 corrections, 4 lifecycle events, 2 archive events |
| v1.2 trial replayed day by day | Matches your spreadsheet on all 7 days. Nobody is inactive on the first evening. |
| 207 targeted checks across the approved findings | 205 passed. Both failures are FU-006. |
| Server killed (`kill -9`) at 40 random moments during saves | 581 confirmed scores, **0 lost**, 0 unreadable files, all recovered on restart |
| Day 0 setup in real Chrome at the real current time | Worked, including both duplicate rejections |
| Snapshot and transfer scripts copied from your documents and run | Transfer works. It refuses a tampered archive and a second install. The snapshot script fails on a new dataset (FU-002). |
| 32 small faults planted in copies of the code | Test suite caught 27 (FU-009). It caught 6 of the 10 that the original audit reported as missed. |

Branch-aware test coverage is 92%, up from 88%.

### Corrections I made to my own tests

- **Two false alarms.** My first runs showed 13 total mismatches and 38 event mismatches. Both came from my test data, which used identical timestamps for two actions. After I fixed the data, there were none.
- **One invalid result.** My first planted-fault run reported a perfect score. An unmodified control also "failed", which showed that my copy step was deleting a needed file. The figures above are from the corrected run, where the control passes.

### Limitations

- **I am the same AI model that wrote the original audit.** I have no memory of that work and relied only on the report in the repository, but shared blind spots are possible.
- **I could not confirm that the files match the Git commit.** History was excluded. Scripts that need Git ran in temporary repositories, whose commits are **not** the audited commit.
- **I did not see your real configuration.**
- **Python 3.10.12, your Pop Box version, was not available.** I used 3.10.20.
- **Not tested:** power loss, other browsers, WSL, or real elapsed time.
- **Encryption prompts were automated.** The transfer test used real AES-256 encryption without a typed passphrase.

---

## New Findings and Regressions

### FU-001: Planned checks cannot detect the v1.0/v1.1 scoring defect

- **Severity:** Medium. **Verified plan gap.** The application itself is correct.
- **Location:** `acceptance-trial-plan.md`, Day 5 row
- **Expected:** The trial fails if inactive members are still charged −3 a day.
- **Actual:** The trial passes. P5 is inactive on only one day without submitting, Day 5, and that day is then corrected to +2. A correction replaces whatever was there, so −3 and 0 both become +2.
- **Evidence:** I changed one line in a copy so that inactive days still cost −3, then ran the plan. The workbook totals, default reports and status labels matched on all 14 days. The defect was visible only before the Day 5 correction: −15 instead of −12.
- **Impact:** A returning defect could go unnoticed in a "passed" trial. Your rehearsal script does check for −12 here, but the manual plan does not mention it.
- **Remediation:** Add the export described in Condition 1. Replacement wording is in the Final Recommendation.
- **Blocks the trial:** Condition. Must be in the plan before 8 January.
- **Regression coverage:** Already in the automated suite and rehearsal script.

### FU-002: The daily snapshot script fails until all seven files exist

- **Severity:** Medium. **Verified procedure defect.**
- **Location:** `daily-evidence-checklist.md`, snapshot script. The source script in `device-transfer-procedure.md` has the same assumption.
- **Expected:** A snapshot can be taken from Day 0 onward.
- **Actual:** The application creates each file the first time it is needed. On a new dataset, `corrections.json` appears on 6 January and `system_events.json` on 9 January. Until then the script stops with an error.
- **Evidence:** On a fresh copy with the cycle and participants created: `cp: cannot stat 'data/submissions.json'`, exit code 1. A retry then fails with "Snapshot exists", because the first attempt left a partial folder. After `reset-dataset`, all seven files exist and the script succeeds.
- **Impact:** Required evidence cannot be collected on the first days. The failure is visible and harms no data.
- **Remediation:** Run the documented reset on Day 0, even if the dataset is already empty, and before creating the cycle.
- **Blocks the trial:** Condition for Day 0.
- **Regression coverage:** Take a Day 0 snapshot as part of setup.

### FU-003: The workbook can show 14 of 14 while v1.2 defects are present

- **Severity:** Low. **Verified plan gap.**
- **Location:** `manual-verification.ods`, "Daily verification" sheet, column P
- **Expected:** The main scoring evidence would expose earlier failures.
- **Actual:** The workbook compares only totals from the inactive-inclusive report. It has no place to record the default report or the status labels, which are where v1.2 failed.
- **Evidence:** I planted ten defects one at a time and ran the plan against each:

| Planted defect | Workbook totals | Default report | Status labels |
|---|---|---|---|
| Inactive days still cost −3 (v1.0, v1.1) | Missed | Missed | Missed |
| Future days counted as missed (v1.2) | Missed | Caught | Caught |
| Default leaderboard blank (v1.2) | Missed | Caught | Missed |
| Everyone shown as inactive (v1.2) | Missed | Missed | Caught |
| Members never become inactive | Missed | Caught | Caught |
| Restoring does not reset the missed-day count | Missed | Caught | Caught |
| A valid −3 treated as a missed day | Missed | Caught | Caught |
| Archived person on the leaderboard (v1.0) | Caught | Caught | Missed |
| Inactive-day corrections ignored (AUD-001) | Caught | Caught | Missed |
| Archived days penalized | Caught | Caught | Caught |

- **Impact:** The workbook alone is not proof of a pass. Your checklist does ask for the default report and statuses, so a careful tester would still catch nine of the ten. FU-001 covers the tenth.
- **Remediation:** Add two columns, "Default roster correct" and "Statuses correct". Expected values are in the next section.
- **Blocks the trial:** No.
- **Regression coverage:** Not applicable.

### FU-004: No rule for tester mistakes, and no deadline for the P3 steps

- **Severity:** Low. **Verified plan gap.**
- **Location:** `acceptance-trial-plan.md`
- **Expected:** A missed entry can be told apart from a software failure.
- **Actual:** The trial needs 53 exact entries over 14 days. The plan does not say how to adjust expected results if you miss one or enter the wrong number. It also gives no exact limits for archiving and restoring P3, although the final total depends on them.
- **Evidence:** P3's calculated final total for different action times:

| Action | Safe window (Berlin time) | If earlier | If later |
|---|---|---|---|
| Archive P3 | 9 Jan 12:00 to 10 Jan 11:59 | 7 | 1 |
| Restore P3 | 11 Jan 12:00 to 12 Jan 11:59 | 1 | 7 |

- **Impact:** One late evening could make a correct application look wrong for the rest of the trial.
- **Remediation:** Add the rule and deadlines from the Final Recommendation.
- **Blocks the trial:** No.
- **Regression coverage:** Not applicable.

### FU-005: An idle browser connection freezes the application

- **Severity:** Low. **Verified regression**, introduced by the AUD-002 repair.
- **Location:** `run_ui.py`, `app.run(threaded=False)`
- **Expected:** Pages respond promptly for one user.
- **Actual:** Chrome sometimes opens a spare connection while you type an address, in case you go there. The server handles one connection at a time, so it waits for that empty connection and ignores everything else.
- **Evidence:** I typed addresses into Chrome's address bar, sometimes without pressing Enter. The server froze for about 8 seconds 4 times in 12 rounds. A threaded control had no freezes. A connection held open blocked it for as long as I held it (25 seconds), on all three Python versions. Ordinary clicking was fine: 90 page loads, slowest 0.32 seconds.
- **Reproduction**, with the UI running:

```python
import socket, time, urllib.request
idle = socket.create_connection(("127.0.0.1", 5000))   # connect, send nothing
start = time.time()
try:
    urllib.request.urlopen("http://127.0.0.1:5000/admin", timeout=10)
    print("answered after", round(time.time() - start, 1), "s")
except OSError as exc:
    print("no answer in 10 s:", exc)
idle.close()
```

- **Impact:** An occasional pause that looks like a crash. No data is lost. The time is read when the server *handles* a request, so a score sent seconds before noon could be handled late and refused.
- **Remediation:** For the trial, add a note: "If a page freezes, wait 10 seconds. Do not restart. Do not submit in the last minute before noon." Later, pass a request handler with `timeout = 1` to `app.run`. In a disposable copy this cut the wait to 0.7 seconds. `test_ui_runner.py` checks the exact launch settings, so it would need updating too.
- **Blocks the trial:** No. I do not recommend changing the launcher now.
- **Regression coverage:** The script above, with an assertion that the reply arrives within 3 seconds.

### FU-006: CLI corrections ignore the "two active cycles" safeguard

- **Severity:** Low. **Verified defect.** Only hand-edited data can trigger it.
- **Location:** `correction_service.py`, `record_correction()`
- **Expected:** With two active cycles, operations refuse and write nothing, in both interfaces.
- **Actual:** The web page refuses. `correction add` succeeds and saves a record.
- **Ambiguity:** `requirements.md` lists the operations that must refuse and does not mention corrections. Decide which you want and add it to the list.
- **Impact:** None in the trial. Cycle creation prevents overlaps, and the plan makes corrections through the UI.
- **Remediation:** Call `select_active_cycle(cycles=cycles, now=created_at, tz=tz)` in `record_correction()` before it loads participants. In a disposable copy, all 564 existing tests plus the one below passed.
- **Blocks the trial:** No.
- **Regression coverage** (fails on the audited build):

```python
import unittest
from datetime import date, datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo
from src.gymchallenge.correction_service import record_correction
from src.gymchallenge.cycle_timeline import CycleIntegrityError
from src.gymchallenge.models import Cycle, Membership


class TestCorrectionCycleAuthority(unittest.TestCase):
    def test_two_active_cycles_block_a_correction(self):
        tz = ZoneInfo("Europe/Berlin")
        at = lambda s: datetime.fromisoformat(s).replace(tzinfo=tz)
        cycles = [
            Cycle(cid, cid, date(2027, 1, 3), date(2027, 1, 16), at("2027-01-02T09:00"))
            for cid in ("winter27", "spring27")
        ]
        member = Membership("winter27", "p1", True, at("2027-01-02T10:00"))
        with (
            patch("src.gymchallenge.correction_service.load_list",
                  return_value=[{"participant_id": "p1"}]),
            patch("src.gymchallenge.correction_service.load_system_events", return_value=[]),
            patch("src.gymchallenge.correction_service.append_row") as save,
        ):
            with self.assertRaises(CycleIntegrityError):
                record_correction(
                    cycle_id="winter27", participant_id="p1",
                    score_day=date(2027, 1, 4), new_points=3, reason="audit",
                    created_at=at("2027-01-07T13:00"), memberships=[member],
                    cycles=cycles, tz=tz, admin="Admin",
                )
        save.assert_not_called()
```

### FU-007: The plan asks you to verify events that no screen shows

- **Severity:** Low. **Verified plan gap.**
- **Location:** `daily-evidence-checklist.md`, "new history including automatic events"; `acceptance-trial-plan.md`, final counts
- **Expected:** Each required check says where to look.
- **Actual:** The History page shows corrections and archive actions only. Automatic inactivity and reactivation events are stored but never displayed. The requirements defer this, but the plan does not explain the alternative.
- **Evidence:** Three automatic events were stored and none appeared on `/admin/history`.
- **Related:** Lifecycle failures are written only to the terminal, and the checklist does not ask you to save that output.
- **Impact:** You could skip the check or record it without evidence.
- **Remediation:** Read `membership_events.json` in the daily snapshot. Start the server with `python3 run_ui.py 2>&1 | tee -a <evidence folder>/server.log`.
- **Blocks the trial:** No.
- **Regression coverage:** Not applicable.

### FU-008: A blank `SECRET_KEY` saves a score, then shows an error

- **Severity:** Low. **Verified defect, not a regression.** The original audit noted it under AUD-011. It is the one case I found where AUD-006 can still happen.
- **Location:** `src/ui/app.py`, `create_app()`; `participant_routes.py`, `submit_page()`
- **Expected:** A saved score is always confirmed, or the application refuses to start.
- **Actual:** With `SECRET_KEY=""` in the environment or `config.py`, a submission returns a server error with one row saved.
- **Impact:** You would see it at once on Day 0, because creating the cycle fails the same way: the cycle is saved and an error page appears.
- **Remediation:** Before Day 0, make sure `SECRET_KEY` is set and not blank. Later, refuse to start when it is blank.
- **Blocks the trial:** No.
- **Regression coverage:** Assert that `create_app()` rejects a blank secret.

### FU-009: Five planted faults were not caught

- **Severity:** Informational. **Verified test gap.** My own tests confirmed that all five behaviors are correct in this build.

| Fault no test caught | Suggested test |
|---|---|
| Participant search returns everyone | Search for one name, expect one result |
| Tied totals not sorted by ID | Two members with equal totals |
| Inactivity starting on a member's last eligible day is skipped | Four misses ending the day before the cycle ends |
| Report uses manual events created after its evaluation time | A later manual event must not change an earlier report |
| CLI report always includes inactive members | Run `report` without the flag, expect the inactive member to be absent |

- **Blocks the trial:** No. Add these after the trial, so the build stays frozen.

### FU-010: Small documentation errors

- **Severity:** Informational. **Verified.** None blocks the trial.
- **The daily schedule table does not display as a table** on GitHub or in most previews. In `acceptance-trial-plan.md`, the heading row has 9 columns and the line below has 10. This is the table you will use every day.
- **"P3 absent in submissions" (Day 7) could be logged as a false defect.** The Submissions page still lists an archived person's earlier scores. Only the name filter and the submit form hide them.
- `operations.md` still says "complete pending AUD-009", which is finished.
- `cli-reference.md` is missing the closing code fence at the end.
- `requirements.md` is missing a full stop between "archived participants" and "Completed-cycle reports".

### Theoretical concern, not verified

**The laptop's clock may be wrong after sleep.** Ubuntu's documentation describes WSL [falling out of sync with Windows after sleep or hibernation](https://ubuntu.com/wsl/docs/stable/explanation/time-sync/). Every score day depends on that clock. I could not test this. After opening the laptop, compare "Gym Local Time" on the submit page with your phone before entering scores.

### Requirements that need a decision, not before the trial

- **Corrections on days when someone was archived.** After restoration, the application accepts and counts them (a total of 2 became 7). The requirements do not say whether it should.
- **Someone archived mid-cycle and never restored.** They are hidden while the cycle is active, then reappear with their score when it closes. This follows your approved rule but may surprise an administrator.

---

## Acceptance Trial Review

### Expected results

I calculated these with my own scoring model before comparing them with your plan. **Every value in your plan and workbook is correct.**

| Day | Closes | P1 | P2 | P3 | P4 | P5 | Default report omits | Inactive on Memberships page |
|---:|---|---:|---:|---:|---:|---:|---|---|
| 1 | 4 Jan | 3 | 1 | 2 | −3 | −3 | nobody | nobody |
| 2 | 5 Jan | 6 | 2 | 4 | −6 | −6 | nobody | nobody |
| 3 | 6 Jan | 9 | 6 | 6 | −9 | −9 | nobody | nobody |
| 4 | 7 Jan | 12 | 7 | 8 | −12 | −12 | P5 | P5 |
| 5 | 8 Jan | 15 | 8 | 5 | −15 | **−12, then −10** | P5 | P5 |
| 6 | 9 Jan | 18 | 9 | 2 | −18 | −6 | nobody | nobody |
| 7 | 10 Jan | 21 | 10 | absent | −21 | −9 | P3 | nobody (P3 not listed) |
| 8 | 11 Jan | 24 | 11 | absent | −24 | −12 | P3 | nobody (P3 not listed) |
| 9 | 12 Jan | 27 | 12 | −1 | −27 | −15 | nobody | nobody |
| 10 | 13 Jan | 30 | 13 | −4 | −30 | −18 | P5 | P5 |
| 11 | 14 Jan | 33 | 14 | −2 | −33 | −13 | nobody | nobody |
| 12 | 15 Jan | 36 | 15 | 0 | −36 | −11 | nobody | nobody |
| 13 | 16 Jan | 39 | 16 | 2 | −39 | −14 | nobody | nobody |
| 14 | 17 Jan | 42 | 17 | 4 | −42 | −17 | nobody | nobody |

Totals are after any correction due that day. P6 never appears in a report. On Days 7 and 8, P3 is missing from both reports. On Day 12, P3 is a real zero, not absent.

**Final counts confirmed:** 6 participants, 5 memberships, 53 submissions, 3 corrections, 2 automatic inactivity events (effective 7 and 13 January) and 2 reactivations (8 and 13 January).

### Workbook

- **Formulas, dates and expected values:** all correct. I typed values in through LibreOffice. Correct entries gave 14 of 14.
- **Absent versus zero:** handled properly. Blank stays PENDING, 0 does not match ABSENT, and `absent` in lower case is accepted. A trailing space (`ABSENT `) shows a false MISMATCH.
- **Gap:** totals only (FU-003).

### Evidence checklist

Strong overall. Daily snapshots with checksums would let you rebuild any day. Gaps: FU-002, FU-004 and FU-007.

One suggestion: next-morning submission is marked "if convenient". It exercises the rule that a morning entry belongs to the previous day, so I would make it required once.

### Device transfer

I ran your documented scripts in order between two isolated copies. They preserved the source commit, all seven data files, the configuration and the evidence folder. They backed up the laptop's old data, and refused both a tampered archive and a second install. Your rehearsal script then confirmed matching reports, no duplicate events and correct results for Days 12 to 14.

**No errors found.** Add the clock check described above.

### Does it cover the earlier failures?

With Condition 1 and the existing checklist, **yes**. All ten planted defects in FU-003 would be caught. The longest period anyone stays inactive is one day, so longer absences rely on the automated tests and my simulations, which cover them.

---

## Deferred Risk Review

### Reasonable to defer during the local trial

| Risk | Why it is acceptable now | When it stops being acceptable |
|---|---|---|
| No login (AUD-010) | Only your own computer can connect | Any other device can reach it, or real people's data is stored |
| Forged requests from other websites (AUD-010) | Synthetic data, one user | Same. For the trial, avoid unfamiliar sites while the server runs. |
| No transactions (AUD-002, AUD-007) | One request at a time. 40 forced kills lost nothing. Repair works. | More than one process or user writes data |
| Records not checked on load (AUD-016) | No supported action creates bad records | You migrate data or edit JSON by hand |
| Raw error pages (AUD-017) | You are the only user and have the terminal | Customers see them |
| Spreadsheet formulas in names (AUD-018) | You type every name | Others can enter names |
| Report filenames (AUD-019) | The plan says to rename exports | You rely on filenames alone. Your v1.1 and v1.2 evidence includes misnamed files, so rename at once. |

**No deferred finding threatens the trial**, provided you follow two rules already in your plan: never run the CLI while the UI is running, and never edit JSON by hand.

### Required before hosting

1. Login, permissions and protection against forged requests
2. A database with transactions and a uniqueness rule for participant, cycle and score day
3. Refusing to start without a strong secret, and a production web server
4. A data check before migration
5. Friendly error pages, saved logs and safe CSV output
6. Scheduled lifecycle processing (HT-001)
7. Removing demo, reset and repair tools from customer builds

---

## Final Recommendation

**Freeze the audited application code now and proceed with the 3 January start**, subject to the two conditions.

### Mandatory code repairs

**None.**

### Mandatory procedure changes

1. **FU-001, before 8 January.** In the Day 5 row, replace "P5 inactive, no ordinary missed penalty. After closure Jan 8 correct P5 Day 5 to +2." with:

   > P5 inactive. After closure Jan 8, export the inclusive CSV **before** correcting: P5 must be −12 (−15 is a FAIL). Then correct P5 Day 5 to +2.

2. **FU-002, on Day 0.** Run `reset-dataset` before creating the cycle, even if the dataset is empty. Then take a Day 0 snapshot to prove the script works.

### Strongly recommended, same editing session

3. **Fix the schedule table (FU-010).** Change the line under the headings to `|---:|---|---|---:|---:|---:|---:|---:|---|`.
4. **Add daily checks for the default report and statuses (FU-003).** Use the table in the previous section.
5. **Add a rule for tester mistakes (FU-004)**, for example:

   > If I miss or mistype an entry, I record it as a tester deviation before looking at any report. I then change that day's planned value in my working copy of the Score plan sheet, using the scoring rules, and explain why. A mismatch counts as a software defect only if it remains after that.

   If the slip changes when someone becomes inactive, recalculate the later days too.
6. **Add the P3 deadlines (FU-004).** Archive between 9 Jan 12:00 and 10 Jan 11:59. Restore between 11 Jan 12:00 and 12 Jan 11:59.
7. **Add three operating notes:** wait 10 seconds if a page freezes (FU-005), save the terminal output (FU-007), and check the clock after the laptop wakes.

### Freezing safely

Adding this report and the plan edits creates a new commit, so the frozen commit will not be `a737eb0`. After committing, run:

```bash
git diff --stat a737eb0 HEAD -- src scripts run_ui.py requirements.txt 'tests/*.py'
```

**It must print nothing.** That shows the code you are testing is the code I audited. Record the new commit in the checklist.

If you create the cycle before 1 January, change the year to 2027 first. The form starts on 2026 and will reject a January date.

### Optional, after the trial

- Drop idle connections in the launcher (FU-005)
- Cover CLI corrections in the cycle safeguard (FU-006)
- Refuse a blank `SECRET_KEY` (FU-008)
- Add the five missing tests (FU-009)
- Show lifecycle events on the History page (FU-007)
- Decide the two open requirement questions
