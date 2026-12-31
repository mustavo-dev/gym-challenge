# Operations guide

Developer/owner instructions for configuring, running, maintaining, testing and releasing gym-challenge. Normal participant and administrator interaction is described in the [user guide](user-guide.md).

## Local installation and configuration

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
```

If `instance/config.py` does not already exist, copy `instance/config.example.py` to it and edit the private file. Never overwrite an existing client configuration inadvertently.

| Key | Purpose |
| --- | --- |
| `CHALLENGE_NAME` | Main UI header, browser title and challenge identity |
| `GYM_NAME` | Gym identity on the admin dashboard and views |
| `ADMIN_NAME` | Admin display name and persisted admin actor metadata |
| `GYM_TIMEZONE` | Scoring, lifecycle, eligibility, report cutoffs, runtime and displayed timestamps; valid IANA timezone, e.g. Europe/Berlin or America/New_York |
| `SECRET_KEY` | Flask session/flash signing secret |

All application instances must explicitly configure a valid IANA gym timezone. There is no implicit UTC fallback. Explicitly configuring UTC remains supported. Generate a unique local secret rather than using the example placeholder, e.g. `python -c 'import secrets; print(secrets.token_hex(32))'`. Keep the actual secret private.

Secret precedence in the current app: environment `SECRET_KEY`, instance configuration, then built-in development fallback. The fallback is suitable only for isolated development/testing; separate production startup enforcement is pending. Hosted production must reject missing, blank or development-fallback secrets; environment-provided secrets are preferred. A secret is not a substitute for authentication or authorization.

Never commit the real configuration, private runtime data, backups, generated exports or credentials. Customer deployment should require configuration changes rather than changes to source or stored data.

## Running locally

Use the activated environment and repository root:

```bash
python3 run_ui.py
```

The supported local launcher binds to http://127.0.0.1:5000, handles requests sequentially and disables debugging and automatic reloading. Use only one server process. Do not expose it on a public network or run CLI operations against the same dataset while the server is running. Stop the server before inspecting or copying runtime data for maintenance.

The CLI is available as `python3 -m src.main --help`; see [CLI reference](cli-reference.md) for all supported commands.

## Data maintenance and recovery

The seven runtime JSON files are listed in the [data model](architecture.md#persistent-data-model). Keep configuration and exported reports separate from them.

- Stop all application and CLI operations before a backup or restore. Copy the complete `data/` directory, including all event files, to a new private location. Preserve original bytes and record the backup time.
- During the acceptance trial preserve a daily backup at a consistent point with the application stopped. Keep backups off the runtime data path; restart the supported launcher afterward.
- Before a repair or recovery, preserve the current records, investigate with an isolated copy and verify the source evidence before modifying any record. Restore a coherent set of files, preserving originally absent files where applicable.
- For ambiguous cycle authority, inspect `cycles.json` and the overlapping windows. Do not silently choose a cycle or rewrite history without verified information.

### Archive State Recovery

An interrupted archive or restoration operation may leave the
participant's stored archival flag inconsistent with recorded
historical events.

Affected operations intentionally fail when this inconsistency
is detected.

Recovery procedure:

1. Stop the application and all runtime data writers.
2. Inspect the participant record and historical system events.
3. Independently verify the latest applicable archival event.
4. Execute the developer-only `system repair-archive-state`
   command documented in the CLI reference.
5. Confirm that archival integrity and normal operations have
   been restored.
6. Retain the pre-repair backup securely.

The recovery utility creates a complete pre-repair backup,
including existing temporary storage files, before modifying
the affected participant's archival flag.

Historical events are never rewritten or fabricated.

Repeated recovery against an already consistent participant
does not modify records or create another backup.

Do not manually alter historical records or attempt recovery
when the authoritative archival event cannot be established.

This utility requires exclusive offline access to runtime data.
Permanent transactional prevention of partial archival writes
remains a hosted-transition requirement.

The recovery utility is restricted to the developer and must
not be exposed through customer-facing administrative controls
or included in customer production distributions.

### Developer-only maintenance

Use the isolated demo generator to create synthetic data. It requires a new output directory outside runtime data and rejects unsafe destinations; it does not change the live dataset. Use an isolated development environment to exercise demo records.

The dataset reset command is destructive. It requires a new backup destination and exact confirmation `RESET`. Stop all application access first. It preserves existing file bytes and a manifest of absent files before reset, aborts if backup fails, and attempts recovery on reset-write failure; retain the backup if recovery fails. The operation preserves config and exports and initializes system history with a reset event. There is no multi-file transaction guarantee. See [CLI reference](cli-reference.md#system) for invocation.

Neither utility nor an associated demo/reset UI is to be distributed in customer production releases.

## Validation

### Automated tests

```bash
./scripts/run.sh test
```

Targeted regression packs can be run with `python -m unittest -v` and the applicable module names. For example:

```bash
python -m unittest -v \
    tests.test_ui_alpha_regressions \
    tests.test_ui_app_config \
    tests.test_ui_config_helpers \
    tests.test_submission_ui_service \
    tests.test_runtime_config
```

```bash
python -m unittest -v \
    tests.test_correction_ops tests.test_correction_service \
    tests.test_cli_correction tests.test_corrections \
    tests.test_inactive_day_corrections
```

```bash
python -m unittest -v \
    tests.test_lifecycle_evaluator tests.test_lifecycle_service \
    tests.test_system_event_ops tests.test_cli_lifecycle \
    tests.test_cli_submission tests.test_report_service \
    tests.test_cli_report
```

Reproduce defects before repair; add regression tests, verify persistence and cross-interface behavior using an isolated runtime, then run the full suite. Prefer actual storage and services where mocks could conceal bugs. Preserve historical acceptance evidence and record audit-specific results in [audit remediation](audits/audit-remediation.md).

### Local smoke test

Before the trial, use fresh synthetic data and a real browser to verify:

- [ ] UI starts; configured challenge, gym and admin names display correctly.
- [ ] Valid submission succeeds and displays recorded timestamp; invalid-window and duplicate submissions are rejected.
- [ ] Participant choice rules, planned/active/closed cycle behavior and enrollment filters work.
- [ ] Correction filtering, validation, history and inactive-day scoring match [requirements](requirements.md).
- [ ] Archive/restore, visibility and historical report behavior meet the accepted contracts.
- [ ] Membership views reflect reconciled history, inactive members can submit, and valid submissions reactivate them.
- [ ] Reports export, UI/CLI totals agree on identical isolated inputs, and repeated reconciliation does not duplicate events.
- [ ] Runtime records are preserved during display-only operations; local persistence safeguards pass.

### Acceptance and release gates

The v1.3 local acceptance trial spans 14 score days. The detailed scenario, expected results, evidence requirements and device-transfer procedure are defined in the [v1.3 acceptance trial package](../tests/v1.3_Acceptance_Trial_2027-01/acceptance-trial-plan.md). The trial uses normal UI interaction, the supported local launcher, no concurrent CLI accesses, daily backups and a frozen validated build. Accelerated verification is not a replacement for the real-time trial.

Before hosted transition:

- [ ] Complete accepted pre-acceptance audit remediation and updated trial plan.
- [ ] Run full automated tests, isolated functional verification, live-browser smoke tests and pre-trial documentation review.
- [ ] Verify a nonblank effective Flask secret without displaying it, initialize the synthetic trial dataset with guarded reset and a verified Day 0 snapshot; freeze the validated commit and pass/review the 14-day local trial.
- [ ] Obtain explicit owner authorization to begin hosted-transition work.
- [ ] Complete required pre-hosted work; confirm configuration portability, no customer-specific hardcodes and explicit secret handling.

Before customer production release:

- [ ] Enforce authentication, participant identity, role-based server-side authorization, CSRF protection and production secret requirements.
- [ ] Use a production server and concurrency-safe, transactional persistence; ensure safe backup/recovery and multi-device operation.
- [ ] Implement HT-001 independent scheduled lifecycle reconciliation using shared backend logic: timezone/DST correctness, downtime catch-up, idempotency, concurrent operation safety and durable scheduler history.
- [ ] Satisfy outstanding security and release findings in the audit remediation record.
- [ ] Exclude developer-only demo/reset modules, CLI commands and controls from customer distributions.
- [ ] Pass hosted and multi-device validation and confirm release readiness.

The developer-only sequential launcher is a temporary local safety measure, not the hosted persistence solution. The original audit is in [audits](audits/gym-challenge-audit-report.md). The [remediation record](audits/audit-remediation.md) owns the accepted audit scope and progress.
