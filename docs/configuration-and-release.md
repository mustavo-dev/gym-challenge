# Configuration and Release Guide

This document explains exactly what must be configured before running or releasing a customer instance of gym-challenge.

The system is now designed to be **config-driven** for customer-specific values.
New client instances should be created by changing configuration, not by editing core code.

---

# Configuration File Location

Create this file:

instance/config.py

This file is not for source control.
It should contain the customer-specific settings for the local instance or hosted deployment.

Required Configuration Keys

Use this template as the starting point:

CHALLENGE_NAME = "Spring Nutrition Challenge"
GYM_NAME = "Example Gym"
ADMIN_NAME = "Example Admin"
GYM_TIMEZONE = "America/New_York"
SECRET_KEY = "replace-with-a-long-random-secret"

What Each Key Does
CHALLENGE_NAME
Used for:
main UI header
browser title
overall challenge identity in the UI

Example:
CHALLENGE_NAME = "Spring Nutrition Challenge"

GYM_NAME
Used for:
admin dashboard gym label
customer-specific gym identity in the UI

Example:
GYM_NAME = "CrossFit Example"

ADMIN_NAME
Used for:
admin dashboard label
admin-facing report text
persisted admin actor/admin metadata in runtime operations

Example:
ADMIN_NAME = "Example Admin"

GYM_TIMEZONE
Used for:
submission scoring window logic
score day calculation
report elapsed-day cutoff logic
displayed runtime timestamps
CLI/runtime timestamp generation
membership eligibility boundaries
automatic lifecycle transition evaluation
historical lifecycle reconciliation
administrative membership event timestamps

This value must be a valid IANA timezone name.

Examples:
GYM_TIMEZONE = "America/New_York"
GYM_TIMEZONE = "Europe/Berlin"
GYM_TIMEZONE = "America/Chicago"

The system default is UTC, but real client instances should always set this explicitly.

SECRET_KEY
Used for:
Flask session handling
flash messages
secure hosted deployment behavior

For local customer instances, this may be stored in instance/config.py.

For hosted deployment, environment variable override is preferred.

Environment takes precedence over instance config.

Example local value:
SECRET_KEY = "replace-with-a-long-random-secret"

Secret Key Precedence

The UI app resolves SECRET_KEY in this order:

SECRET_KEY from environment
SECRET_KEY from instance/config.py
development fallback inside the app factory

For hosted deployment, use an environment variable whenever possible.

Local Run Commands

From the repository root:

Activate the virtual environment:
source .venv/bin/activate

Run the CLI:
python3 -m src.main --help

Run the Flask UI:
python3 run_ui.py

Local Validation Commands

Run the full automated test suite from the repository root:

```bash
./scripts/run.sh test
```

Run targeted regression packs when investigating individual
application behaviors.

Complete isolated functional verification for significant
backend and cross-interface repairs.

Automated validation and functional verification must be
followed by sustained local acceptance testing before
hosted deployment preparation.

New Client Release Process

For a new client instance:

1. Prepare a clean repository checkout.
2. Create instance/config.py.
3. Configure CHALLENGE_NAME, GYM_NAME, ADMIN_NAME,
   GYM_TIMEZONE, and SECRET_KEY.
4. Activate the virtual environment and install dependencies.
5. Run automated tests.
6. Run local functional verification and smoke tests.
7. Complete the applicable local acceptance trial.
8. Complete required pre-hosted work.
9. Prepare hosted deployment.
10. Complete hosted and multi-device validation.
11. Confirm release readiness.

The next acceptance trial for the current v1.2 repair
phase must span 14 score days.

Hosted Deployment Note

The project remains focused on local repair and validation.

The intended sequence is:

local defect repair
→ automated and functional validation
→ documentation alignment
→ 14-score-day local acceptance trial
→ required pre-hosted work
→ hosted deployment preparation
→ hosted and multi-device validation
→ client release

Hosted deployment should use:

- Environment-provided SECRET_KEY.
- Customer-specific instance configuration.
- The same configured gym timezone used during local QA.
- Appropriate authentication and authorization.
- Concurrency-safe persistent storage.
- Independent scheduled lifecycle reconciliation.

The current local application performs lifecycle
reconciliation on access and through explicit operations.

Independent scheduled lifecycle execution remains deferred
under HT-001.

Release Checklist

Before progressing toward hosted deployment, confirm:

- [ ] instance/config.py exists.
- [ ] Customer-specific values are configured.
- [ ] GYM_TIMEZONE is explicitly configured.
- [ ] SECRET_KEY is configured.
- [ ] Automated tests pass.
- [ ] Local functional verification passes.
- [ ] Local smoke testing passes.
- [ ] The required local acceptance trial passes.
- [ ] Required pre-hosted work is complete.
- [ ] No customer-specific values remain hardcoded in runtime code.

Before production release, also confirm:

- [ ] Hosted deployment validation passes.
- [ ] Multi-device validation passes.
- [ ] Hosted security requirements are satisfied.
- [ ] Scheduled lifecycle reconciliation is operational.
- [ ] Hosted persistence and concurrency requirements are satisfied.
