# gym-challenge

**Current Version:** `1.2.0-dev`

**Current Status:** Local repair and pre-acceptance validation phase. Seven repair groups have been implemented and functionally verified. Sustained local acceptance testing and hosted deployment preparation remain required before production release.

`gym-challenge` is a Python CLI and Flask UI application for managing recurring fitness challenges. It handles participants, cycle membership, daily score submissions, missed-day penalties, inactive and reactivation behavior, admin corrections, leaderboard reporting, and system history.

The project began as a way to replace a manual tracking process with a tool built around the actual rules and workflow of the challenge. Development has included multiple week-long acceptance trials used to compare program behavior against expected real-world outcomes, identify defects, and refine requirements before release.

## User Roles and Interfaces

- **Participants:** Submit daily challenge scores through the
  participant-facing Flask UI.
- **Administrators:** Manage participants, cycles, memberships,
  corrections, leaderboard reports, archival state, and
  administrative history through the Flask UI.
- **Developer/Owner:** Uses the CLI, automated tests, diagnostics,
  maintenance commands, and isolated demonstration utilities.

Normal customer operation is intended to be UI-first.

These operational roles describe intended application usage.
Production authentication and server-side authorization remain
required before hosted deployment.

## Current Capabilities

The system currently includes:

- Participant management
- Challenge cycle management
- Cycle membership management
- Daily participant score submission
- Missed-submission penalties
- Inactive and reactivation lifecycle behavior
- Admin corrections
- Leaderboard report generation
- System archive and restore actions
- Administrative history and event visibility
- Configuration-driven challenge, gym, admin, and timezone values

## Current Development State

Version `1.2.0-dev` remains in active development following the
seven-day acceptance trial that exposed scoring and membership
lifecycle inconsistencies.

Completed repair groups include:

1. Shared membership lifecycle reconciliation.
2. Archive-aware scoring and membership lifecycle integrity.
3. Isolated deterministic demo data generation.
4. Developer-only dataset reset and administrative state integrity.
5. Historical correction precedence.
6. Cycle state and operational boundaries.
7. Chronological administrative display integrity.

On December 28, 2026, accelerated integrated functional verification
passed against commit `3a25f32`.

The verification exercised a 14-score-day cycle using real JSON
persistence, Flask request handling, CLI command execution, and
controlled evaluation timestamps.

All 11 functional checkpoints passed, including repeated inactivity
and reactivation transitions and identical UI and CLI leaderboard results.

Subsequent repairs received additional automated regression coverage
and isolated functional verification.

As of December 29, 2026, the full automated regression suite passes
all 477 tests with no outstanding automated test failures.

Current priorities are:

1. Complete remaining pre-acceptance investigations.
2. Review outstanding dependency security findings.
3. Complete local smoke testing and pre-trial review.
4. Conduct the next 14-score-day local acceptance trial.
5. Complete required pre-hosted work.
6. Prepare for hosted deployment and multi-device validation.

Accelerated functional verification does not replace sustained
real-time acceptance testing.

The project is not yet ready for production release.

## Acceptance Testing

Development has included three major acceptance-testing phases:

### v1.0 — Alpha Trial

The first full week-long trial tested the initial CLI and local Flask UI implementation. It exposed multiple issues involving scoring, inactive participants, cycle behavior, corrections, and administrative workflow.

### v1.1 — Beta Trial

The second week-long trial validated repairs made after alpha testing. It exposed a major lifecycle defect: participants were not automatically becoming inactive during normal UI operation because the lifecycle logic existed only as manual CLI commands.

### v1.2 — Release-Candidate Validation Trial

The third seven-day trial tested the repaired inactive and reactivation lifecycle. It confirmed some corrected behavior while exposing additional membership-state and leaderboard inconsistencies.

These lifecycle defects have since undergone a shared backend repair and accelerated functional verification.

The next acceptance trial will span 14 score days to validate repeated inactivity and reactivation periods under sustained real-time application use.

## Configuration

Customer-specific values are loaded from:

```text
instance/config.py
```

A safe example configuration is provided at:

```text
instance/config.example.py
```

Example:

```python
CHALLENGE_NAME = "Spring Nutrition Challenge"
GYM_NAME = "Example Gym"
ADMIN_NAME = "Example Admin"
GYM_TIMEZONE = "America/New_York"
SECRET_KEY = "replace-with-a-long-random-secret"
```

The real `instance/config.py` file is excluded from Git and should not be committed.

Configuration controls:

- `CHALLENGE_NAME` — challenge identity displayed in the UI
- `GYM_NAME` — gym identity displayed in admin views
- `ADMIN_NAME` — admin-facing identity and persisted admin metadata
- `GYM_TIMEZONE` — scoring-window calculations, score-day logic, report cutoffs, and runtime timestamps
- `SECRET_KEY` — Flask session and flash-message security

For the complete configuration model, see [`docs/configuration-and-release.md`](docs/configuration-and-release.md).

## Local Setup

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a local configuration file:

```bash
cp instance/config.example.py instance/config.py
```

Then edit `instance/config.py` with the appropriate local values.

## Running the Application

Run the CLI:

```bash
python3 -m src.main --help
```

Run the Flask UI:

```bash
python3 run_ui.py
```

The local UI launcher processes HTTP requests sequentially and
binds to the local loopback interface. Debugging and automatic
source reloading are disabled.

Concurrent CLI and UI operations against the same runtime
dataset are not supported during local acceptance testing.

## Testing

The repository includes automated unit and regression tests covering scoring, cycles, memberships, corrections, submissions, configuration, lifecycle behavior, storage, leaderboard generation, and UI services.

Run the full automated test suite from the repository root:

```bash
./scripts/run.sh test
```

Targeted lifecycle validation can be performed with:

```bash
python3 -m unittest -v \
    tests.test_lifecycle_evaluator \
    tests.test_lifecycle_service \
    tests.test_system_event_ops \
    tests.test_cli_lifecycle \
    tests.test_cli_submission \
    tests.test_report_service \
    tests.test_ui_alpha_regressions \
    tests.test_cli_report
```

Integrated functional verification exercises actual application workflows and persistent runtime data in an isolated test environment.

Acceptance-test evidence is preserved separately from the automated test suite so actual observed behavior can be compared against intended requirements.

Automated tests and accelerated functional verification do not replace sustained real-time acceptance testing.

## Project Structure

```text
gym-challenge/
├── data/                  Runtime JSON data location
├── docs/                  Requirements, architecture, and release documentation
├── exports/               Generated leaderboard exports
├── instance/              Local configuration and safe example template
├── scripts/               Helper scripts
├── src/
│   ├── gymchallenge/      Core domain and scoring logic
│   └── ui/                Flask application, routes, services, templates, and static files
└── tests/                 Automated tests and acceptance-trial evidence
```

Runtime JSON files, generated CSV exports, and the real local configuration are excluded from Git.

## Supporting Documentation

- [`docs/00-requirements.md`](docs/00-requirements.md)
- [`docs/01-data-model.md`](docs/01-data-model.md)
- [`docs/02-cli-spec.md`](docs/02-cli-spec.md)
- [`docs/architecture_overview.md`](docs/architecture_overview.md)
- [`docs/configuration-and-release.md`](docs/configuration-and-release.md)
- [`docs/ui-architecture.md`](docs/ui-architecture.md)
- [`docs/ui-runbook.md`](docs/ui-runbook.md)

## Release Direction

The current development path is:

```text
v1.2 local defect repair
→ automated regression validation
→ local functional verification
→ documentation alignment and pre-trial review
→ 14-score-day local acceptance trial
→ required pre-hosted work
→ hosted deployment preparation
→ hosted and multi-device validation
→ release readiness
```

The long-term goal is for standard deployment to require configuration changes rather than customer-specific edits to core application logic.
