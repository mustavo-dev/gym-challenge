# Configuration and Release Guide

This document explains exactly what must be configured before running or releasing a customer instance of gym-challenge.

The system is now designed to be **config-driven** for customer-specific values. New client instances should be created by changing configuration, not by editing core code.

## Configuration File Location

Create this file:

`instance/config.py`

This file is not for source control. It should contain the customer-specific settings for the local instance or hosted deployment.

## Required Configuration Keys

Use this template as the starting point:

```python
CHALLENGE_NAME = "Spring Nutrition Challenge"
GYM_NAME = "Example Gym"
ADMIN_NAME = "Example Admin"
GYM_TIMEZONE = "America/New_York"
SECRET_KEY = "replace-with-a-long-random-secret"
```

## What Each Key Does

### `CHALLENGE_NAME`

Used for:

- Main UI header
- Browser title
- Overall challenge identity in the UI

Example:

```python
CHALLENGE_NAME = "Spring Nutrition Challenge"
```

### `GYM_NAME`

Used for:

- Admin dashboard gym label
- customer-specific gym identity in the UI

Example:

```python
GYM_NAME = "CrossFit Example"
```

### `ADMIN_NAME`

Used for:

- Admin dashboard label
- admin-facing report text
- Persisted admin actor/admin metadata in runtime operations

Example:

```python
ADMIN_NAME = "Example Admin"
```

### `GYM_TIMEZONE`

Used for:

- Submission scoring window logic
- Score day calculation
- Report elapsed-day cutoff logic
- Displayed runtime timestamps
- CLI/runtime timestamp generation
- Membership eligibility boundaries
- Automatic lifecycle transition evaluation
- Historical lifecycle reconciliation
- Administrative membership event timestamps

This value must be a valid IANA timezone name.

Examples:

```python
GYM_TIMEZONE = "America/New_York"
GYM_TIMEZONE = "Europe/Berlin"
GYM_TIMEZONE = "America/Chicago"
```

The system default is UTC, but real client instances should always set this explicitly.

### `SECRET_KEY`

Used for:

- Flask session handling
- Flash messages
- Secure hosted deployment behavior

For local customer instances, this may be stored in `instance/config.py`.

For hosted deployment, environment variable override is preferred.

Environment takes precedence over instance config.

Example local value:

```python
SECRET_KEY = "replace-with-a-long-random-secret"
```

## Secret Key Precedence

The UI app resolves `SECRET_KEY` in this order:

1. `SECRET_KEY` from environment
2. `SECRET_KEY` from `instance/config.py`
3. development fallback inside the app factory

### Development and Production Boundary

The current app factory includes a predictable development-only
fallback secret for local development and testing.

This fallback is not suitable for production operation.

Before hosted customer deployment, the application must enforce
explicit secret configuration and reject missing, blank, or
development-fallback secret values in production mode.

The current local implementation does not yet enforce a separate
production startup mode.

Production secret enforcement belongs to the required pre-hosted
security work.

## Local Run Commands

From the repository root:

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Run the CLI:

```bash
python3 -m src.main --help
```

Run the Flask UI:

```bash
python3 run_ui.py
```

The local runner uses a sequential, loopback-only execution
configuration with debugging and automatic source reloading
disabled.

This configuration mitigates concurrent HTTP writes during
controlled local operation. It is not a production hosting
solution.

Hosted deployments must implement appropriate transactional
persistence, concurrency protection, and production server
configuration before customer use.

## Local Validation Commands

Run the full automated test suite from the repository root:

```bash
./scripts/run.sh test
```

Run targeted regression packs when investigating individual application behaviors.

Complete isolated functional verification for significant backend and cross-interface repairs.

Automated validation and functional verification must be followed by sustained local acceptance testing before hosted deployment preparation.

## New Client Release Process

For a new client instance:

1. Prepare a clean repository checkout.
2. Create `instance/config.py`.
3. Configure `CHALLENGE_NAME`, `GYM_NAME`, `ADMIN_NAME`, `GYM_TIMEZONE`, and `SECRET_KEY`.
4. Activate the virtual environment and install dependencies.
5. Run automated tests.
6. Run local functional verification and smoke tests.
7. Complete the applicable local acceptance trial.
8. Complete required pre-hosted work.
9. Prepare hosted deployment.
10. Complete hosted and multi-device validation.
11. Confirm release readiness.

The next acceptance trial for the current v1.2 repair phase must span 14 score days.

## Hosted Deployment Note

The project remains focused on local repair and validation.

The intended sequence is:

```text
local defect repair
→ automated and functional validation
→ documentation alignment
→ 14-score-day local acceptance trial
→ required pre-hosted work
→ hosted deployment preparation
→ hosted and multi-device validation
→ client release
```

Hosted deployment should use:

- Environment-provided `SECRET_KEY`.
- Customer-specific instance configuration.
- The same configured gym timezone used during local QA.
- Appropriate authentication and authorization.
- Concurrency-safe persistent storage.
- Independent scheduled lifecycle reconciliation.

The current local application performs lifecycle reconciliation on access and through explicit operations.

Independent scheduled lifecycle execution remains deferred under HT-001.

## Release Checklist

Before progressing toward hosted deployment, confirm:

- [ ] `instance/config.py` exists.
- [ ] Customer-specific values are configured.
- [ ] `GYM_TIMEZONE` is explicitly configured.
- [ ] `SECRET_KEY` is configured.
- [ ] Automated tests pass.
- [ ] Local functional verification passes.
- [ ] Local smoke testing passes.
- [ ] The required local acceptance trial passes.
- [ ] Required pre-hosted work is complete.
- [ ] No customer-specific values remain hardcoded in runtime code.
- [ ] Confirm developer-only demo generation modules, CLI commands,
  and demonstration controls are excluded from customer
  production distributions.
- [ ] Confirm developer-only dataset reset modules, CLI commands, and
  associated controls are excluded from customer production
  distributions.

Before production release, also confirm:

- [ ] Hosted deployment validation passes.
- [ ] Multi-device validation passes.
- [ ] Hosted security requirements are satisfied.
- [ ] Scheduled lifecycle reconciliation is operational.
- [ ] Hosted persistence and concurrency requirements are satisfied.
