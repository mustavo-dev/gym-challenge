# Gym Challenge — System Design Summary

gym-challenge is a Python application for managing recurring fitness challenges through a CLI and Flask web interface.

The application uses five logical layers:

1. Interface Layer
2. Application Service Layer
3. Domain Logic Layer
4. Storage Layer
5. Data Layer

## Interface Layer

The CLI entry point is:

`src/main.py`

The Flask application entry point is:

`src/ui/app.py`

The interfaces support participant management, cycle management, memberships, submissions, administrative corrections, reporting, and system operations.

Interfaces are responsible for input handling, runtime configuration access, and result presentation.

## Application Service Layer

Shared application services coordinate domain operations and persistence.

Primary services include:

- `submission_service.py`
- `correction_service.py`
- `lifecycle_service.py`
- `report_service.py`

The service layer ensures consistent application behavior across supported CLI and Flask UI execution paths.

## Domain Logic Layer

The domain logic layer implements authoritative challenge business rules.

Responsibilities include:

- Daily scoring and participation rules.
- Membership eligibility.
- Cycle and scoring-window boundaries.
- Missed-day penalties.
- Automatic lifecycle transition evaluation.
- Membership timeline reconstruction.
- Administrative correction validation.
- Leaderboard computation.

Business rules remain independent of UI presentation and CLI command handling.

## Membership Lifecycle Design

Automatic inactivity occurs after four consecutive completed, eligible score days without valid participation.

A valid submission reactivates an eligible inactive member.

Lifecycle evaluation reconstructs transitions chronologically, including multiple inactivity and reactivation periods within a single cycle.

Membership events preserve historical transitions while membership records represent reconciled membership state.

Automatic event persistence is idempotent.

Reporting uses reconstructed membership history to ensure that inactive score days do not incorrectly incur penalties.

## Storage Layer

Storage helpers coordinate JSON record access and persistence operations.

Storage code must not independently redefine challenge business rules.

## Data Layer

Runtime data is stored locally under `data/`.

The runtime files are:

- `participants.json`
- `memberships.json`
- `membership_events.json`
- `submissions.json`
- `corrections.json`
- `cycles.json`
- `system_events.json`

Leaderboard CSV exports are written under `exports/`.

## Configuration

Customer-specific identity and runtime environment values are supplied through `instance/config.py`.

Runtime configuration includes gym identity, challenge identity, administrative identity, configured timezone, and application secret values.

## Local Runtime Model

Lifecycle reconciliation occurs through applicable application access, successful submissions, administrative operations, reporting, and explicit CLI reconciliation.

The local application does not currently run a continuously executing lifecycle scheduler.

## Hosted Transition

The application remains focused on local repair and acceptance validation.

Future hosted work includes independent scheduled lifecycle execution, shared service reuse, database-backed persistence, and concurrency-safe application operations.

Hosted development must not begin until the required local validation and pre-hosted work have been completed.
