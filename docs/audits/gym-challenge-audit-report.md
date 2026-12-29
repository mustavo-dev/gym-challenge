# Gym Challenge: Independent Software Engineering Audit

- **Baseline:** commit `8834464` (`88344649dbc0b99bb37e2d38f4ecbb002d601585`), version `1.2.0-dev`
- **Audit date:** 29 December 2026
- **Conclusion:** **CONDITIONALLY READY** for the 14-score-day local acceptance trial

---

## A. Executive Summary

**The scoring and lifecycle engine is sound.** I wrote a second scoring model from your requirements and data-model documents and compared it with the application on 6,000 random cycles. All 14,372 leaderboard totals, 18,000 membership states and 18,000 automatic event histories matched, once both treated corrections on inactive days the same way (that open question is AUD-001). The current code also reproduces your manual v1.2 spreadsheet on all seven days, using the data from the trial that failed.

**The v1.2 failure is fixed.** In June the application counted days that had not happened yet as missed days, which marked everyone inactive. That no longer happens.

**The remaining risks are around the engine, not in it.** Three need action before the trial:

| | Issue | Why it matters for the trial |
|---|---|---|
| **AUD-001** | A correction on an inactive day is accepted and confirmed, but the leaderboard ignores it. | You would log it as an unexplained score mismatch, which is a "hold" result. |
| **AUD-002** | Two requests that overlap can lose a score or corrupt a data file. | One corrupted file stops the whole application. A one-line change removes the risk inside the web app. |
| **AUD-003** | There is no written plan for the 14-day trial, and the v1.2 script contradicts current rules. | Correct behavior would be recorded as failure. |

**It is not ready for hosting.** There is no login, no protection against forged requests, and the development debugger is on. Those are expected at this stage, but each blocks hosted deployment.

### Findings at a glance

| ID | Severity | Finding | Type | Disposition |
|---|---|---|---|---|
| AUD-001 | High | Corrections on inactive days are confirmed, then ignored | Verified defect | Before local trial |
| AUD-002 | High | Overlapping writes lose scores or corrupt files | Verified defect | Mitigate before trial, full fix before hosting |
| AUD-003 | Medium | No 14-day trial plan; old script conflicts with current rules | Verified gap | Before local trial |
| AUD-004 | Medium | The screen that failed in v1.2 has no test of its status label | Verified test gap | Before hosting |
| AUD-005 | Medium | Wrong or missing timezone is silent and invisible | Verified defect | Before hosting; check by hand before trial |
| AUD-006 | Medium | A score can be saved while the user sees a server error | Verified defect | Before hosting |
| AUD-007 | Medium | An interrupted archive stops the whole cycle, with no recovery tool | Verified by fault injection | Before hosting; rehearse recovery before trial |
| AUD-008 | Medium | Archived participants can still be corrected and deactivated | Verified defect | Before hosting |
| AUD-009 | Medium | Archiving someone removes them from closed-cycle leaderboards | Verified, needs a decision | Before hosting |
| AUD-010 | High (hosted) | No authentication, authorization or CSRF protection | Verified, known deferral | Before hosting |
| AUD-011 | High (hosted) | Debugger on, public fallback secret, blank secret accepted | Verified, partly known | Before hosting |
| AUD-012 | Low | Reports and CLI ignore the "two active cycles" safeguard | Verified defect | Before hosting |
| AUD-013 | Low | Manual deactivation can report success and do nothing | Verified defect | Deferred |
| AUD-014 | Low | Form problems you reported in v1.1 and v1.2 are still there | Verified defect | Deferred |
| AUD-015 | Low | CLI-created participants have no `archived` field | Verified defect | Deferred |
| AUD-016 | Low | Stored records are not checked when loaded | Theoretical risk, effects demonstrated | Before hosting |
| AUD-017 | Low | Storage failures reach users as raw errors | Verified defect | Before hosting |
| AUD-018 | Low | Participant names can become spreadsheet formulas | Verified defect | Before hosting |
| AUD-019 | Low | The two CLI report types overwrite the same file | Verified defect | Deferred |
| AUD-020 | Low | `scripts/run.sh` fails on a fresh checkout | Verified defect | Deferred |
| AUD-021 | Info | Unused code, some of it with its own passing tests | Design recommendation | Deferred |

**Severity scale**

- **High:** can lose data, or give a wrong or unexplained score. "High (hosted)" means high only once other people can reach the application.
- **Medium:** breaks a documented rule on a supported path, or is hard to recover from.
- **Low:** minor, or needs unusual conditions.

---

## B. Audit Coverage and Limitations

### Reviewed

- All 54 Python files under `src/`, plus templates, scripts and configuration examples.
- All documents under `docs/`, `README.md` and `Changelog.md`.
- Runtime evidence, the three trial records, the three verification spreadsheets, and most of the exported leaderboards.
- The test suite: I ran all of it, read a small number of tests in full, and surveyed the rest by name, mocking and coverage.

### Coverage checklist

| Area | Code read | Tested dynamically | Result |
|---|---|---|---|
| 1. Requirements and business logic | Yes | Yes | AUD-001, 008, 009, 012 |
| 2. Scoring and reporting | Yes | Yes | Engine correct; AUD-001, 009, 019 |
| 3. Membership lifecycle | Yes | Yes | Engine correct; AUD-013 |
| 4. Temporal correctness | Yes | Yes | Correct; AUD-005 is configuration |
| 5. Cycle and participant management | Yes | Yes | AUD-008, 012, 015 |
| 6. Persistence and integrity | Yes | Yes | AUD-002, 006, 007, 016, 017 |
| 7. CLI and UI consistency | Yes | Yes | Reports identical; AUD-005, 008, 012, 015 |
| 8. Security | Yes | Yes | AUD-010, 011, 018 |
| 9. Architecture | Yes | Not applicable | AUD-021 |
| 10. Test quality | Yes | Yes | AUD-004, section D |
| 11. Historical trials | Yes | Yes, v1.2 replayed | AUD-003, 014 |

### Existing tests actually executed

- `464 of 464 passed` on Python 3.13.18 with the pinned dependencies. This confirms the figure in your README.
- They also passed at six other simulated dates and times between 31 December 2026 and February 2030, and with a real `instance/config.py` present. The suite does not depend on today's date.
- Branch-aware coverage of `src/` is 88% overall. It is near 100% in the scoring core and much lower in the admin UI services.

### Additional verification performed

| Check | Result |
|---|---|
| Independent scoring model vs application, 6,000 random cycles in 7 timezones, including daylight saving changes, year end, late joins, departures, archives, manual events and corrections | 0 mismatches, with AUD-001 handled the application's way |
| Same data with the app opened often vs opened once at the end, 1,500 cycles | Identical results |
| Repeating a report on unchanged data, 6,000 cycles | No duplicate events, no changes |
| UI vs CLI report files, 600 reports | Byte-identical |
| Ordering, ties and rank numbers, 1,500 reports, 317 of them with ties | All correct |
| v1.2 trial data replayed day by day | Matches your spreadsheet on all 7 days |
| 14-day rehearsal through real UI requests, compared with totals worked out by hand | All 5 totals match |
| Overlapping requests against the real `run_ui.py` server | Data loss and errors (AUD-002) |
| Simulated disk failures during archive, submission and dataset reset | AUD-006, AUD-007; reset recovered byte for byte |
| 28 small faults deliberately added to the code | Tests caught 18 (section D) |
| Known-vulnerability scan of `requirements.txt` with `pip-audit` | None found |

**Representative scores, worked out by hand** (cycle 4–17 January 2027, New York time):

| Member | Pattern | By hand | Application |
|---|---|---|---|
| A | 3 points daily, day 8 corrected to −1 | 13×3 − 1 = 38 | 38 |
| B | 5, 5, misses days 3–6, inactive days 7–10, 4 on day 11, then 3 misses | 10 − 12 + 4 − 9 = −7 | −7 |
| C | Two inactive periods, each ended by a submission on the first inactive day | −12 + 0 − 12 + 2 − 9 + 5 = −26 | −26 |
| D | Joins between windows on day 3 | −3 + 8 − 3 − 3 − 12 = −13 | −13 |
| F | Archived day 4, restored day 6 | 10 − 3 − 3 − 3 + 1 − 12 = −10 | −10 |

### Limitations

- **I could not confirm that the files match the Git commit.** Repository metadata was excluded, so I relied on `source-commit.txt`.
- **I did not see your real `instance/config.py`.** AUD-005 explains why you should check it by hand.
- **No real browser was used.** I sent HTTP requests and read the returned pages. JavaScript in `cycle_form.js` was read, not run.
- **Time was simulated.** This does not replace the real-time trial.
- **My model ignores corrections on inactive days, as the application does.** That rule is disputed in AUD-001, so the match does not prove it is right.
- **I adjusted my scoring model once.** The first run showed 34 membership-state differences. They came from my test data, which included manual events the application rejects, and from my model missing the noon switch to the next score day. No leaderboard total differed at any point.
- **Departures** (`left_at`) were tested with prepared data, because no screen or command sets that field.
- **I opened 2 of the 8 trial screenshots.**
- The audit used disposable copies. All 234 supplied files were still unchanged, by SHA-256, after the test work.

---

## C. Findings

### AUD-001: Corrections on inactive days are confirmed, then ignored

- **Severity:** High
- **Confidence:** High. **Verified defect**, caused by requirements that conflict.
- **Location:** `src/gymchallenge/scoring_engine.py`, `build_leaderboard()`, lines 311–318. Acceptance happens in `correction_ops.py`, `validate_correction()`, lines 18–129.
- **Expected:** Corrections "must override base scoring for the relevant participant and score day" (`00-requirements.md` line 227), and may target eligible days regardless of current inactive status (line 223).
- **Observed:** The correction is saved and the admin sees "Correction added for participant." The total does not change, and nothing says so.
- **Evidence:** A member missed four days and became inactive on 8 January. Two +5 corrections, for 8 and 9 January, left the total at −12. The same +5 on 7 January, an active day, moved it to −4. In the random comparison, 470 of 14,372 totals would differ if these corrections counted. An existing unit test (`test_leaderboard_auto_reactivate.py` lines 108–111) expects the exclusion, so the engine and the requirements disagree.
- **Failing test (I ran this; it returns −12):**

```python
def test_accepted_correction_changes_the_total(self):
    tz = ZoneInfo("America/New_York")
    at = lambda s: datetime.fromisoformat(s).replace(tzinfo=tz)
    cycle = Cycle("winter27", "Winter 2027", date(2027, 1, 4), date(2027, 1, 17), at("2027-01-03T09:00"))
    member = Membership("winter27", "p1", True, at("2027-01-03T10:00"))
    fix = Correction("c1", "winter27", "p1", date(2027, 1, 8), 5, "form was down",
                     at("2027-01-10T13:00"), "Admin")
    report = build_cycle_report(
        cycle_id="winter27", cycles=[cycle], memberships=[member], membership_events=[],
        submissions=[], corrections=[fix],
        participant_rows=[{"participant_id": "p1", "first_name": "A", "last_name": "B"}],
        as_of=at("2027-01-10T14:00"), tz=tz, include_inactive=True,
    )
    self.assertEqual(report.leaderboard, [("p1", -7)])  # four misses (-12) plus 5
```

- **Impact:** The trial deliberately mixes inactivity and corrections, so you are likely to meet this. It looks like a scoring bug and cannot be explained from the screen.
- **Remediation:** Choose one rule, then make the requirements, code and existing test agree.
    - **Option A, count them (my recommendation):** add the corrected points even on an inactive day, without reactivating the member. This matches the requirements as written.
    - **Option B, reject them:** refuse the correction and explain why.
    - **Workaround today:** if the person really took part, use a late CLI submission (`submission add --submitted-at ...`). It counts the score and reactivates them. Any missed days after it then cost −3 again.
- **Regression test:** The test above, or its opposite if you choose Option B. Also check that the member stays inactive.
- **Disposition:** **Required before local acceptance trial.**

### AUD-002: Overlapping writes lose scores or corrupt files

- **Severity:** High
- **Confidence:** High. **Verified defect.** Documented as deferred, but the documents do not mention file corruption.
- **Location:** `storage_ops.py`, `append_row()`, lines 8–11. `storage_json.py`, `save_list()`, lines 32–48, where the temporary filename is fixed at line 43. `run_ui.py` line 8.
- **Expected:** A score reported as successful is stored, and data files stay readable.
- **Observed:** Every save reads the whole file, adds a row, and writes the whole file back. When two requests overlap, both read the same starting list and the second save erases the first. This is called a *race condition*. Both saves also use the same `.tmp` file, so their contents can mix.
- **Evidence:** I ran the real `run_ui.py` server and sent pairs of submissions, 60 pairs per row:

| Situation | Gap | Clean | A confirmed score was lost | Server error |
|---|---|---|---|---|
| 390 stored scores | 0 ms | 21–26 | 9–11 | 25–28 |
| 390 stored scores | 2 ms | 47–52 | 2–11 | 2–6 |
| 390 stored scores | 5 ms or more | 60 | 0 | 0 |
| 60 stored scores, many members becoming inactive at once | 10 ms | 0–1 | 0 | 59–60 |
| 60 stored scores, many members becoming inactive at once | 50 ms or more | 60 | 0 | 0 |

Ranges cover two runs. In a separate test using the application's own code on a very small dataset, `submissions.json` was left as invalid JSON in 8 of 50 rounds.

- **Reproduction:** Start the UI during an open window, then send two `POST /submit` requests for different participants at the same moment. Repeat about 50 times.
- **Impact:** One person clicking normally is very unlikely to trigger it. Several people submitting at 20:00 could. Running CLI commands while the UI is handling a request carries the same risk. A corrupted file makes most pages fail until someone repairs it by hand.
- **Remediation:**
    - **For the trial:** change `run_ui.py` line 8 to `app.run(debug=True, threaded=False)`, so requests are handled one at a time. I tested this in a disposable copy: 360 of 360 overlapping pairs were clean. Also avoid CLI commands while the UI is in use, and copy the `data/` folder daily.
    - **For hosting:** move to a database with transactions and a uniqueness rule on participant, cycle and score day.
- **Regression test:** Send 10 simultaneous submissions to a threaded server. Assert that 10 rows exist and the JSON loads.
- **Disposition:** Full fix **required before hosted deployment**. The one-line mitigation is a condition of the trial.

### AUD-003: No plan for the 14-day trial, and the old script conflicts with current rules

- **Severity:** Medium
- **Confidence:** High for the conflicts. I can only say that no plan was in the package. **Verified gap.**
- **Location:** `tests/v1.2_Acceptance_Trial_Data/v1.2_acceptance_trial_build.md`; `00-requirements.md` line 405.
- **Expected:** Written steps and pass/fail rules that match the build under test.
- **Observed:** The newest script covers 7 days and expects behavior that has since changed:

| v1.2 script | Current behavior |
|---|---|
| Submit 1, then correct to 5 on the same day (line 264) | Rejected until the window closes at 12:00 the next day |
| "Display-name-only exports remain correct" (lines 134, 466) | The CSV now also contains Participant ID, by requirement |
| Reset the data from the admin page (lines 67, 156) | Reset exists only in the CLI and needs a backup folder |

- **Evidence:** In the runtime evidence, all four corrections for score day 24 June were created that same evening, between 20:15 and 20:21. Today each would be refused with "Corrections may only be applied to completed score days."
- **Reproduction:** Follow the Day 3 correction step of the v1.2 script on the current build.
- **Impact:** Correct behavior could be logged as a failure, or a real failure could be excused.
- **Remediation:** Write a 14-day plan before Day 1 (outline in section F). Include a fallback cycle: identifiers such as `winter27` can be used once only, and cycles cannot be deleted, so an abandoned trial needs a different season or a full reset.
- **Regression test:** Not applicable. Keep expected daily totals in the plan and compare them each day.
- **Disposition:** **Required before local acceptance trial.**

### AUD-004: The screen that failed in v1.2 has no test of its status label

- **Severity:** Medium
- **Confidence:** High. **Verified test gap.** The screen itself works correctly.
- **Location:** `src/ui/services/membership_ui_service.py`, `get_memberships_for_list()`, line 53. Both tests that load this page replace the function with a fake (`test_ui_alpha_regressions.py` line 1452, `test_membership_service.py` line 311).
- **Expected:** The v1.2 symptom, "every participant is showing as inactive" on the Memberships page, is protected against returning.
- **Observed:** I swapped the "Active" and "Inactive" labels in a copy, and all 464 tests still passed.
- **Evidence:** Coverage of this file is 28%. My replay of the v1.2 data through the real page showed correct labels at all four times checked.
- **Reproduction:** Swap the two words on line 53 and run the suite.
- **Impact:** A future change could bring back the exact v1.2 symptom with a fully passing suite.
- **Remediation:** Add one test that uses real JSON files and the real page.
- **Regression test:** Load the v1.2 evidence, request `/admin/memberships` at 26 June 13:00 Berlin time, and assert P1–P4 are Active and P5 is Inactive.
- **Disposition:** Required before hosted deployment. Worth adding now if you change code for AUD-001.

### AUD-005: A wrong or missing timezone is silent and invisible

- **Severity:** Medium
- **Confidence:** High. **Verified defect.**
- **Location:** `src/ui/app.py` lines 26–31. `src/gymchallenge/runtime_config.py` lines 10–23. `templates/admin/dashboard.html`.
- **Expected:** Real instances "must be expected to set `GYM_TIMEZONE` explicitly" (requirements line 36). UI and CLI use the same configuration.
- **Observed:**
    - With no `config.py`, the application runs in UTC with no warning.
    - No screen names the configured timezone. You asked for this in the v1.1 trial notes.
    - The UI finds its configuration from the project folder, but the CLI uses the folder you run it from. The data location does not change with it.
    - A misspelled timezone lets `/admin` load normally while `/submit` returns a server error.
- **Evidence:** The same cycle opened at `20:00+09:00` when the CLI ran from the project folder, and at `20:00+00:00` when it ran from another folder against the same data.
- **Reproduction:** Rename `instance/config.py`, start the UI, and look for any warning.
- **Impact:** Every window, score day and penalty shifts by the UTC offset. The scores look plausible but are wrong.
- **Remediation:** Show the timezone and current local time on the dashboard and submit page. Refuse to start when the timezone is missing or invalid. Make the CLI look for configuration relative to the project folder, as the data path already does.
- **Regression test:** Assert that startup fails without a timezone, and that the CLI gives the same cycle window from two different folders.
- **Disposition:** Required before hosted deployment. **Check it by hand before Day 1:** `python3 -m src.main cycle show --cycle-id <id>` prints the opening time with its UTC offset.

### AUD-006: A score can be saved while the user sees a server error

- **Severity:** Medium
- **Confidence:** High. **Verified defect.**
- **Location:** `src/ui/routes/participant_routes.py`, `submit_page()`, lines 99–121. The CLI has the same order in `main.py` lines 159–185.
- **Expected:** An error means the score was not recorded.
- **Observed:** The score is saved first, then lifecycle processing runs. If that second step fails, the user gets a server error. Retrying says the score is already recorded.
- **Evidence:** With a simulated failure in lifecycle processing, the response was 500 and one row was saved. In the overlapping-request test, 133 of 141 requests answered with an error had saved the score.
- **Reproduction:** Make `reconcile_cycle_lifecycle` raise an exception, then submit a score.
- **Impact:** Participants and testers get contradictory messages. The score itself is safe, and the next page load repairs the lifecycle state.
- **Remediation:** Once the score is saved, always report success. Catch and log lifecycle errors, because reconciliation repeats on the next access.
- **Regression test:** Force a reconciliation failure. Assert the success message, one stored row, and a correct state after the next page load.
- **Disposition:** Required before hosted deployment.

### AUD-007: An interrupted archive stops the whole cycle

- **Severity:** Medium
- **Confidence:** High for the effect. **Verified by fault injection.** The trigger, a crash or full disk between two saves, is unlikely. Partly documented in `decisions.md` lines 465–473.
- **Location:** `src/ui/routes/admin_routes.py`, `system_page()`, lines 492–507.
- **Expected:** Inconsistent archive history must block processing (requirements line 82), and there should be a practical way to recover.
- **Observed:** Archiving writes the history event, then the participant flag. If the second write fails, every participant in every cycle that person belongs to is blocked. Archive and Restore are blocked too, so the UI cannot repair it.
- **Evidence:** After a simulated disk failure, `/submit` returned 503 for everyone, reports were refused, and both Archive and Restore returned the same mismatch message.
- **Reproduction:** Make `save_list` in `admin_routes.py` raise an error, then archive a participant.
- **Impact:** One bad write stops the trial until someone edits JSON by hand. The integrity check works as designed; the missing part is recovery.
- **Remediation:** Add a CLI command that finishes the interrupted operation when the last history event has no matching flag.
- **Regression test:** Interrupt between the two saves, run the repair command, and assert that submissions work and history is unchanged.
- **Disposition:** Required before hosted deployment. Before the trial, write down and rehearse the manual fix: set `archived` in `participants.json` to match the last event in `system_events.json`.

### AUD-008: Archived participants can still be corrected and deactivated

- **Severity:** Medium
- **Confidence:** High. **Verified defect.**
- **Location:** `correction_ops.py`, `validate_correction()`, lines 18–129. `lifecycle_service.py`, `record_manual_lifecycle_event()`, lines 317–413.
- **Expected:** Archived participants must not appear in normal correction eligibility paths (requirements line 63).
- **Observed:** The form hides them, but the server never checks. A direct request or the CLI succeeds.
- **Evidence:** With the participant archived, a direct `POST /admin/corrections`, `correction add` and `membership deactivate` all reported success. In a separate check, a correction made while archived counted in the leaderboard after restoration.
- **Reproduction:** Archive a member, then run `correction add` for them on a completed day.
- **Impact:** Scores can change for someone who is meant to be out of normal operations.
- **Remediation:** Reject archived participants inside the shared services. If you want to allow it, change the requirement instead.
- **Regression test:** Assert rejection through both the service and a direct HTTP request, with no row written.
- **Disposition:** Required before hosted deployment.

### AUD-009: Archiving someone removes them from closed-cycle leaderboards

- **Severity:** Medium
- **Confidence:** High on behavior. **Verified, but needs a product decision.**
- **Location:** `report_service.py`, `build_cycle_report()`, lines 119–129. `templates/admin/system.html` lines 35–39.
- **Expected:** Two requirements pull apart. Archived participants are excluded from normal exports (line 305), while historical cycles must remain reportable (line 318). The System page also promises that archiving preserves "reporting history".
- **Observed:** Reports use the participant's archive state today, not their state when the cycle ran.
- **Evidence:** In a closed cycle, first place (38 points) disappeared after being archived two weeks later. Everyone else moved up one rank. The History page's participant filter also stops offering archived people.
- **Reproduction:** Close a cycle, export it, archive the winner, and export again.
- **Impact:** A final result can change long after the challenge ends.
- **Remediation:** Decide the rule. I suggest excluding people from a closed cycle only if they were archived when it closed, or adding an "include archived" option. Correct the warning text in either case.
- **Regression test:** Export a closed cycle, archive a member, export again, and assert the outcome you chose.
- **Disposition:** Required before hosted deployment. During the trial, do not archive anyone whose result you need.

### AUD-010: No authentication, authorization or CSRF protection

- **Severity:** High (hosted). Informational for the local trial.
- **Confidence:** High. **Verified, and a known deferral.**
- **Location:** All routes in `src/ui/routes/`.
- **Expected:** Requirements lines 393–395 demand authentication and server-side authorization before hosting. They do not mention CSRF, which is a forged request sent by another website through your browser.
- **Observed:** Anyone who can reach the application can use every admin page and submit scores for anyone. Requests from other sites are accepted.
- **Evidence:** `POST /admin/participants` with `Origin: http://evil.example` created a participant.
- **Reproduction:** Send that request with `curl` while the UI is running.
- **Impact:** Acceptable on `127.0.0.1` with synthetic data. The deferral stops being acceptable as soon as the application is reachable from another device, including a phone on your Wi-Fi, or holds real participant data.
- **Remediation:** Add admin login, participant identity, CSRF tokens, secure cookie settings and a limit on login attempts.
- **Regression test:** For every admin route, assert that an anonymous request is refused and that a post without a token is refused.
- **Disposition:** Required before hosted deployment.

### AUD-011: Unsafe development defaults

- **Severity:** High (hosted). Low for the local trial.
- **Confidence:** High. **Verified.** The documents defer production secret checks, but do not mention the debugger.
- **Location:** `run_ui.py` line 8. `src/ui/app.py` line 22 and lines 33–36.
- **Expected:** Production requires an explicit, nonblank secret (requirements lines 389–391).
- **Observed:**
    - The UI always starts with the interactive debugger. A server error shows source paths and a PIN-protected Python console.
    - With no configuration, the signing secret is the public text `dev-secret-key`.
    - `SECRET_KEY=""` in the environment overrides a good configured value. A score is then saved, and the user sees a server error.
- **Evidence:** A damaged `cycles.json` produced the debugger page. The blank secret produced a 500 with one row saved.
- **Reproduction:** Start the UI with `SECRET_KEY= python3 run_ui.py` and submit a score.
- **Impact:** Limited locally, because the server listens only on `127.0.0.1`. If hosted, the debugger could allow code to run on the server.
- **Remediation:** Take debug mode from configuration with a default of off. Refuse to start in production without a strong secret. Host with a production WSGI server.
- **Regression test:** Assert that production mode refuses missing, blank and fallback secrets, and that debug is off.
- **Disposition:** Required before hosted deployment.

### AUD-012: Reports and the CLI ignore the "two active cycles" safeguard

- **Severity:** Low
- **Confidence:** High. **Verified defect**, but only hand-edited or damaged data can trigger it.
- **Location:** `lifecycle_service.py`, `reconcile_cycle_lifecycle()`, lines 212–315. `report_service.py`, `generate_cycle_report()`, lines 241–286.
- **Expected:** Ambiguous active-cycle authority must prevent normal submissions and affected lifecycle processing (requirements lines 109–110).
- **Observed:** The submit and memberships pages refuse. The UI report, `report`, `system reconcile-lifecycle` and `membership deactivate` continue.
- **Evidence:** With two overlapping cycles, `/submit` returned 503, but the UI report succeeded and wrote two automatic inactivity events.
- **Reproduction:** Copy the active cycle in `cycles.json` under a new ID, then run a report.
- **Impact:** Lifecycle records can be written while the data is known to be inconsistent. Cycle creation prevents overlaps in normal use.
- **Remediation:** Move the check into `reconcile_cycle_lifecycle()` so every path inherits it.
- **Regression test:** With two active cycles, assert that all entry points refuse and no file changes.
- **Disposition:** Required before hosted deployment.

### AUD-013: Manual deactivation can report success and do nothing

- **Severity:** Low
- **Confidence:** High. **Verified defect** in the message. The precedence rule itself is documented.
- **Location:** `main.py`, `cmd_membership_deactivate()`, lines 239–258. `lifecycle_service.py` lines 317–413.
- **Expected:** Reactivation wins on the same score day (requirements line 278). The admin should be told when that cancels their action.
- **Observed:**
    - Deactivating someone who already submitted that day prints "Recorded manual inactivity", but they stay active.
    - After a same-day reactivation, further deactivations for that day never take effect.
    - Repeating a command adds duplicate events.
    - Deactivating someone who is already inactive replaces the displayed start date with the later one.
- **Evidence:** After deactivate, reactivate, deactivate, deactivate on one day, the member was active and four events were stored. Scores were correct throughout.
- **Reproduction:** Submit a score, then run `membership deactivate` for the same score day.
- **Impact:** Confusing records and messages; no wrong totals.
- **Remediation:** Print the resulting state after reconciliation. Reject exact duplicates and changes that would have no effect.
- **Regression test:** Assert that the output states the member's actual status.
- **Disposition:** Deferred enhancement. During the trial, deactivate from the next score day.

### AUD-014: Form problems from earlier trials are still there

- **Severity:** Low
- **Confidence:** High. **Verified defect.** The server rejects all invalid input.
- **Location:** `templates/admin/corrections.html` line 74. `admin_routes.py` lines 298–317. `templates/participant/submit.html`.
- **Expected:** Forms reflect the rules the server enforces.
- **Observed:**
    - The correction field still allows −10 to 10. The limit is −3 to 5. You noted this in v1.1, and in v1.2 a 10-point correction was accepted.
    - Loading a score day outside every cycle still lists all participants with no message. You noted this in v1.1.
    - Between 12:00 and 20:00 the submit form looks open and gives no notice that the window is closed.
- **Evidence:** I found all three in the returned HTML. A 10-point correction and a 15:00 submission were both rejected on posting.
- **Reproduction:** Open `/admin/corrections?score_day=2030-01-05`.
- **Impact:** Friction, and repeat entries in the trial log.
- **Remediation:** Set `min="-3" max="5"`. Show "No cycle contains this score day" with an empty list. Show when the next window opens.
- **Regression test:** Assert the limits and messages in the rendered pages.
- **Disposition:** Deferred enhancement. The first item is a one-line edit.

### AUD-015: CLI-created participants have no `archived` field

- **Severity:** Low
- **Confidence:** High. **Verified defect.**
- **Location:** `main.py`, `cmd_participant_add()`, lines 69–91, compared with `admin_routes.py` lines 98–128.
- **Expected:** Every participant record includes its archival state (requirements lines 46–52).
- **Observed:** The UI writes `archived: false`; the CLI leaves the field out.
- **Evidence:** I created one participant each way and compared the stored fields. Neither path has an effective test: removing the save step from the UI version still passed the whole suite.
- **Reproduction:** Run `participant add` and open `participants.json`.
- **Impact:** None today, because readers treat a missing value as "not archived". It would surface when moving to a database.
- **Remediation:** Create `participant_service.py` with one `record_participant()` used by both. This is the only create operation without a shared service.
- **Regression test:** Assert that both interfaces store identical fields.
- **Disposition:** Technical debt.

### AUD-016: Stored records are not checked when loaded

- **Severity:** Low
- **Confidence:** High on the effects, low likelihood. **Theoretical risk:** I found no normal action that creates these records.
- **Location:** `src/gymchallenge/loaders.py`. `lifecycle_service.py` line 145.
- **Expected:** Reporting reflects reconstructed history rather than stored state alone (requirements line 284).
- **Observed and evidence**, using hand-edited data:
    - A duplicated membership row lists the person twice and shifts every rank below.
    - A member stored as inactive with no reason stays inactive even after a valid submission, and is missing from the default report.
    - A stored 10-point correction is counted if it is the latest. Your v1.2 evidence contains one, superseded by a later correction.
- **Reproduction:** Copy a row in `memberships.json` and run a report.
- **Impact:** The documented recovery method for integrity errors is hand-editing JSON, which is how such mistakes happen.
- **Remediation:** Add a read-only `system check-data` command that reports duplicates, unknown references, out-of-range values and impossible states.
- **Regression test:** One small damaged dataset per rule.
- **Disposition:** Required before hosted deployment, as part of data migration.

### AUD-017: Storage failures reach users as raw errors

- **Severity:** Low
- **Confidence:** High. **Verified defect.**
- **Location:** `main.py` lines 551–556, which catch only `ValueError`. `admin_routes.py` lines 80–85 and `participant_routes.py` lines 23–24, which handle only two integrity errors.
- **Expected:** A clear message, plus a log entry for diagnosis.
- **Observed:** A truncated `submissions.json` gives a server error on the submit, submissions and memberships pages. A failed dataset reset prints a Python traceback that contains the useful message.
- **Evidence:** Both reproduced. The reset did restore the original files byte for byte.
- **Reproduction:** Truncate `submissions.json` and open `/submit`.
- **Impact:** Slower diagnosis during a trial. The application has only one logging call.
- **Remediation:** Add a general error page and log file. Catch `DatasetResetError` and `OSError` in the CLI. Name the damaged file in the message.
- **Regression test:** Assert a friendly response and a log entry for damaged JSON.
- **Disposition:** Required before hosted deployment.

### AUD-018: Participant names can become spreadsheet formulas

- **Severity:** Low
- **Confidence:** High that the text reaches the CSV unchanged. I did not open it in a spreadsheet program. **Verified defect.**
- **Location:** `report_service.py`, `render_report_csv()`, lines 288–309.
- **Expected:** Exported names are treated as text.
- **Observed:** A last name starting with `=` is written as is, and spreadsheet programs may run it as a formula.
- **Evidence:** A last name of `=HYPERLINK(...)` appeared unchanged at the start of both the ID and name columns.
- **Reproduction:** Add that participant to a cycle and export the leaderboard.
- **Impact:** Negligible while only you enter names. It matters once others can.
- **Remediation:** Prefix cells that start with `=`, `+`, `-` or `@` with an apostrophe, and limit allowed name characters. HTML pages already escape names correctly.
- **Regression test:** Export such a name and assert that it is neutralized.
- **Disposition:** Required before hosted deployment.

### AUD-019: The two CLI report types overwrite the same file

- **Severity:** Low
- **Confidence:** High. **Verified defect.**
- **Location:** `main.py`, `cmd_report()`, lines 60–64.
- **Expected:** Default and inactive-inclusive reports can both be kept.
- **Observed:** Both write `exports/leaderboard_<cycle_id>.csv`, so the second replaces the first, as does the next day's report.
- **Evidence:** Two runs left one file.
- **Reproduction:** Run `report` with and without `--include-inactive`.
- **Impact:** Trial evidence can be lost silently.
- **Remediation:** Add the report type and date to the filename.
- **Regression test:** Run both and assert that two files exist.
- **Disposition:** Deferred enhancement. During the trial, export from the UI or rename files at once.

### AUD-020: `scripts/run.sh` fails on a fresh checkout

- **Severity:** Low
- **Confidence:** High. **Verified defect.**
- **Location:** `scripts/run.sh` lines 5–15.
- **Expected:** The documented test command works, or explains what is missing.
- **Observed:** The script creates `.venv` but never installs the requirements. Running it with no arguments always fails, because the CLI needs a command.
- **Evidence:** On a clean copy, `./scripts/run.sh test` ran 365 tests with 10 import errors instead of 464 passes.
- **Reproduction:** Copy the repository without `.venv` and run the script.
- **Impact:** A false alarm for anyone who skips the README's install step.
- **Remediation:** Install the requirements when creating the environment. Make the default action start the UI or print help.
- **Regression test:** Run the script on a clean checkout in continuous integration.
- **Disposition:** Technical debt.

### AUD-021: Unused code with its own passing tests

- **Severity:** Informational
- **Confidence:** High, from searching every reference. **Design recommendation.**
- **Location:** None of these are used by the running application:
    - `scoring_engine.detect_auto_inactive()`
    - `reactivation_ops.py` (whole file)
    - `system_event_ops.append_missing_auto_inactive_events()` and `append_missing_auto_reactivate_events()`
    - `cycle_rules.cycle_accepts_timestamp()`
    - `membership_store.py` (whole file), still shown in the architecture diagram
    - `models.Participant`
- **Expected:** One implementation of each lifecycle rule (`decisions.md` line 286).
- **Observed:** The old rules remain beside the new ones. `build_leaderboard()` lines 275–301 also repeats a reactivation search that the lifecycle service has already done.
- **Evidence:** `test_auto_inactive.py`, `test_reactivation_ops.py` and `test_system_reactivation_ops.py` hold 8 tests that check only unused code. `test_membership_store.py` is an exact copy of the source file and contains no tests.
- **Reproduction:** Search `src/` for each name.
- **Impact:** A later fix could be made in the wrong copy.
- **Remediation:** Delete the unused code and its tests in one commit, after the trial.
- **Regression test:** The remaining suite should still pass.
- **Disposition:** Technical debt.

### Security concerns by category

| Category | Findings |
|---|---|
| Affects controlled local operation | None directly. AUD-002 and AUD-005 affect local reliability. |
| Must be addressed before hosting | AUD-002, 010, 011, 017, 018. Also exclude demo generation and dataset reset from customer builds, which nothing currently enforces. |
| Optional future improvements | Security headers, audit export, participant-level permissions, automated dependency scanning |

---

## D. Test Coverage Assessment

**Overall:** the suite is strong on backend rules and weak on what users see. I added 28 small faults to copies of the code, and 18 were caught. (A 29th turned out to change nothing observable, so I left it out.) Of the 10 missed, 7 were in the UI or CLI layer.

| Fault that no test caught | Why it matters |
|---|---|
| Active and Inactive labels swapped on the Memberships page | The v1.2 symptom (AUD-004) |
| Archived people included in admin dropdowns | Requirements line 63 |
| Correction page always finds no matching cycle | Corrections would stop working; the tests replace this lookup with a fake |
| UI participant creation saves nothing | The page has no real test |
| CLI stores the first name as the last name | The command has no real test |
| UI submissions stored with source `manual` | Documented source rule |
| Participant search returns everyone | The filter is never tested |
| Tied totals not sorted by participant ID | Requirements line 303 |
| Inactivity starting on a member's final eligible day is skipped | Boundary case |
| Report includes manual events created after its evaluation time | Historical accuracy; no current screen can trigger it |

**Main pattern:** many route tests replace the services they call with fakes (*mocks*), so they prove a function was called, not that the page works.

**Recommended additions, in order:**

1. One end-to-end test that uses real JSON files and a fixed clock to run 14 days through HTTP requests, then checks the leaderboard, the Memberships page and the CLI report.
2. The v1.2 evidence as a permanent replay test, checked against your spreadsheet each day.
3. A correction on an inactive day (AUD-001).
4. Overlapping submissions (AUD-002).
5. A failure between each pair of file saves (AUD-006, AUD-007).
6. Direct HTTP requests that skip the forms: archived participant, non-member, out-of-range points.
7. Tied totals.

**No incorrect expectations found**, apart from the test that conflicts with the requirements in AUD-001.

---

## E. Documentation Discrepancies

| Document | Says | Actual |
|---|---|---|
| `00-requirements.md` 223–227 | Corrections override scoring, whatever the current inactive status | Ignored on inactive days (AUD-001) |
| `00-requirements.md` 63 | Archived participants excluded from correction eligibility | Only the form excludes them (AUD-008) |
| `00-requirements.md` 109–110 | Ambiguous cycles block lifecycle processing | Reports and the CLI continue (AUD-012) |
| `00-requirements.md` 46–52 | Every participant has an archival state | Missing from CLI records (AUD-015) |
| `system.html` 35–39 | Archiving preserves reporting history | Removed from every leaderboard (AUD-009) |
| `architecture_developer.md` 81 | `membership_store.py` is part of storage | Never used (AUD-021) |
| `decisions.md` 144–157 | Next gate is a 7-day trial | Superseded by the 14-day requirement; mark it as superseded |
| `Changelog.md` 315 and trial scripts | Leaderboard exports display names only | Four columns, including Participant ID |
| Several files | Work deferred "under HT-001" | No document in the package defines HT-001 |

---

## F. Local Acceptance Readiness

# CONDITIONALLY READY

**Why not READY:** AUD-001 is likely to appear in a trial that combines corrections with inactivity, and you would have no way to explain it. AUD-002 is unlikely with one tester, but it could end the trial, and the mitigation is one line.

**Why not NOT READY:** the scoring, lifecycle, archive, timezone and reporting logic passed every comparison I made. Every critical defect from the earlier trials is fixed.

### Conditions before Day 1

1. **Decide and implement the AUD-001 rule**, with its test.
2. **Set `threaded=False`** in `run_ui.py`. Do not run CLI commands while the UI is in use.
3. **Write the 14-day plan** with current rules and expected daily totals.
4. **Confirm the timezone** with `cycle show`, run from the project folder.
5. **Copy `data/` every day** at a fixed time, and rehearse the AUD-007 recovery once.
6. **Rerun the full suite, then freeze the code.** With debug on, saving a source file restarts the server.

### Suggested trial scenarios

| Scenario | Expected result |
|---|---|
| Miss 4 days, stay away 2 more, then submit | −12, then 0 per day, then the score counts and the member is Active |
| Go inactive a second time in the same cycle | The same pattern repeats |
| Correct a completed active day | The total changes by the difference |
| Correct an inactive day | The rule you choose for AUD-001 |
| Correct a day whose window is still open | Rejected |
| Submit at 20:00, 23:59, 00:01 and 11:59 | All count for the correct score day |
| Submit between 12:00 and 20:00 | Rejected, no row saved |
| Archive for two days, then restore | No penalty on the exempt days; missed-day count restarts |
| Leave the application closed for 5 days | The next access rebuilds the same history |
| Export daily from the UI and the CLI | Identical files |

### Earlier trial failures

| Failure | Trial | Status now | Protected by a test? |
|---|---|---|---|
| Submission accepted outside the window | v1.0 | Fixed, rechecked | Yes |
| Correction accepted for a non-member | v1.0 | Fixed | Yes |
| Archived participant on the leaderboard | v1.0 | Fixed, rechecked | Yes |
| −3 continued after four misses | v1.0, v1.1 | Fixed, rechecked | Yes |
| Whole cycle penalized from day 1 | v1.0, v1.1 | Fixed, rechecked | Yes |
| Default leaderboard blank | v1.2 | Fixed, replayed | Yes, in the report service |
| Everyone shown as inactive | v1.2 | Fixed, replayed | Backend yes, page no (AUD-004) |
| Totals wrong from day 5 | v1.2 | Fixed, replayed | Backend yes, no replay test |
| 10-point correction accepted | v1.2 | Rejected, but the form still offers it | Server yes, form no (AUD-014) |
| Timezone not shown anywhere | v1.1 | **Still open** (AUD-005) | No |
| Out-of-cycle day still lists participants | v1.1 | **Still open** (AUD-014) | No |

**Cause of the v1.2 failure:** the evidence shows that at 20:04 on 22 June, the first evening, the application recorded inactivity for all five members, effective 26 and 27 June. It had counted days that had not happened. `evaluate_lifecycle()` now stops at the last completed score day, and `test_future_days_do_not_trigger_inactivity` checks this.

---

## G. Prioritized Action List

### Now: correctness and integrity, before the trial

1. Decide and fix corrections on inactive days (AUD-001).
2. Set `threaded=False` in `run_ui.py` (AUD-002).
3. Write the 14-day trial plan (AUD-003).
4. Check the configured timezone and rehearse recovery (AUD-005, AUD-007).
5. While the code is open, make two small additions: the Memberships page test (AUD-004) and the −3 to 5 form limits (AUD-014).

### Next: before hosted deployment

6. Authentication, authorization and CSRF protection (AUD-010).
7. Production settings: debug off, strong secret required, production server (AUD-011).
8. Database with transactions, plus a data check before migration (AUD-002, AUD-016).
9. Always report a saved score as saved (AUD-006).
10. Archive recovery command (AUD-007).
11. Archived-participant rules (AUD-008, AUD-009).
12. Required timezone, shown on screen (AUD-005).
13. Active-cycle check inside the shared service (AUD-012).
14. Error pages, logging and CSV safety (AUD-017, AUD-018).
15. A customer build that excludes demo generation and dataset reset.
16. A document that defines HT-001 and the other deferred work.

### Later: optional improvements

17. Clearer manual deactivation messages (AUD-013).
18. Shared participant service (AUD-015).
19. Report filenames and `run.sh` (AUD-019, AUD-020).
20. Remove unused code (AUD-021).
21. Watch page speed as history grows. The Memberships page took 0.02 seconds with 420 scores and 1.2 seconds with 10,800 scores across 6 cycles, because it recalculates every closed cycle on each visit.
