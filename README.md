# gym-challenge

A Python and Flask application for managing recurring fitness challenges, replacing manual tracking with consistent daily scoring, membership lifecycle management, administrative corrections and leaderboard reporting.

**Development status:** v1.3.0-rc.1 prepared following the independent follow-up audit and owner-approved final regression coverage and archival correction repair. Freeze the validated commit before Day 0; sustained local acceptance remains pending. This is not a production-ready release. The current version is recorded in `Version`; outstanding audit work and validation results are tracked in [audit remediation](docs/audits/audit-remediation.md).

## Who uses it?

- **Participants:** Submit daily scores using the web interface.
- **Administrators:** Manage participants, cycles, memberships, corrections, reports, archival state and history using the web interface.
- **Developer/owner:** Maintain, test and diagnose the application using the CLI and isolated development utilities.

These describe intended operational roles, not implemented authentication or authorization.

## Quick start (local development)

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create and edit a private configuration using the example at `instance/config.example.py` (do not overwrite an existing configuration). Follow the [operations guide](docs/operations.md) for configuration, secrets and safe local execution.

```bash
python run_ui.py
```

Open http://127.0.0.1:5000. Use the supported local launcher only; do not expose this development application publicly or operate the CLI against the same dataset while the UI is running.

## Documentation

| Document | Purpose |
| --- | --- |
| [Requirements](docs/requirements.md) | Authoritative business rules and functional contracts |
| [Architecture](docs/architecture.md) | Developer design, shared services, persistence and data model |
| [Operations](docs/operations.md) | Setup, configuration, maintenance, validation and release gates |
| [User guide](docs/user-guide.md) | Participant and administrator workflows |
| [CLI reference](docs/cli-reference.md) | Developer command syntax and usage |
| [Decisions](docs/decisions.md) | Historical design decisions and rationale |
| [Changelog](Changelog.md) | Historical changes, release and validation milestones |
| [Independent audit](docs/audits/gym-challenge-audit-report.md) | Original external review of the audited build |
| [Follow-up audit](docs/audits/gym-challenge-follow-up-audit-report.md) | Independent review of the v1.3 development baseline |
| [Audit remediation](docs/audits/audit-remediation.md) | Approved audit contracts, outstanding findings and verification evidence |

## Maintaining documentation

Update only the document whose responsibility changed: requirements for business rules, architecture for technical design/schema, operations for deployment or validation procedures, user guide for user-facing workflows, and CLI reference for command changes. Record significant design decisions in the decisions log, milestone changes in the changelog and audit remediation evidence in its dedicated record. Do not copy entire rules or rolling test counts into multiple documents; link to the authoritative section instead. Historical records describe their original point in time.

## Repository layout

```text
gym-challenge/
├── data/          Local runtime JSON (private)
├── docs/          Documentation and audit records
├── exports/       Generated CSV reports (private)
├── instance/      Private configuration and safe example
├── scripts/       Development helpers
├── src/
│   ├── gymchallenge/   Shared backend
│   └── ui/             Flask UI
└── tests/         Automated tests and historical acceptance evidence
```

Runtime JSON, generated exports and the real instance configuration must not be committed.

## Testing and release direction

```bash
./scripts/run.sh test
```

The previous alpha, beta and v1.2 trials exposed scoring and lifecycle defects. The [next local trial](tests/v1.3_Acceptance_Trial_2027-01/acceptance-trial-plan.md) spans 14 score days, January 3–16, 2027, with final closure January 17 at noon Europe/Berlin. Automated tests and accelerated functional verification do not replace sustained acceptance testing. The [operations guide](docs/operations.md) defines release gates; the [audit remediation record](docs/audits/audit-remediation.md) tracks current blockers. Customer deployment remains deferred.
