# Gym Challenge UI Architecture

This document describes the architecture used by the Flask UI layer.

The UI is designed to stay thin while the backend logic remains authoritative. Customer-specific identity and runtime environment values are now handled through configuration rather than hardcoded route or template values.

System-wide application architecture is documented in the
[System Architecture Overview](architecture_overview.md) and
[Developer Architecture](architecture_developer.md).

This document focuses on Flask routes, UI services, template
rendering, and integration with authoritative backend services.

## Architecture Overview

The UI follows a layered design:

```text
Flask Route
↓
UI Service / Config Helper
↓
Shared Backend Application Services
↓
Domain Logic / Storage Operations
↓
JSON Runtime Data
```

Example request path:

```text
GET /admin/submissions
          |
          v
admin_routes.py
  - Read filter and sort request parameters
          |
          v
submission_ui_service.py
  - Load participant and submission JSON records
  - Convert stored rows into domain objects
  - Derive score days and display names
  - Construct administrative display rows
          |
          v
Filter and sort through UI service functions
          |
          v
Return prepared display rows to the Flask route
          |
          v
Render admin/submissions.html
          |
          v
HTTP response
```

Example runtime-config path:

```text
POST /submit
↓
participant_routes.py
↓
src/ui/config.py (get_ui_timezone)
↓
Shared submission validation and persistence
(submission_service.py)
↓
Shared lifecycle reconciliation
(lifecycle_service.py)
↓
Redirect / submission feedback
```

## Design Principles

### 1. Backend Logic Remains Authoritative

The backend/domain layer defines the real rules for:

- Cycle rules
- score-day logic
- Scoring rules
- Membership status
- Correction behavior
- Leaderboard behavior
- auto-inactive / reactivation behavior

The UI must not invent alternate business rules.

### 2. Routes Stay Thin

Routes should coordinate request handling and page rendering, not own large amounts of business logic.

Routes are responsible for:

- Accepting request input
- Validating required request fields
- Delegating to UI services and backend helpers
- Coordinating redirects / flashes / template rendering

Routes should not hardcode customer identity or environment-specific assumptions.

### 3. UI Services Shape Display Data

UI services are responsible for:

- Resolving display names
- Formatting timestamps
- Preparing rows for templates
- Filtering and sorting list views
- Exposing auditability fields needed by admin pages

Examples:

- `src/ui/services/submission_ui_service.py`
- `src/ui/services/membership_ui_service.py`
- `src/ui/services/cycle_ui_service.py`
- `src/ui/services/history_ui_service.py`

### 4. UI Config Helpers Supply Flask-Context Runtime Values

The UI layer now includes:

`src/ui/config.py`

This is used for Flask-context configuration access such as:

- Configured gym timezone
- Configured admin actor name

Examples:

- `get_ui_timezone()`
- `get_admin_actor_name()`

These helpers are used in Flask routes/services where current app config is available.

### 5. Non-Flask Runtime Config Uses Shared Runtime Helpers

Non-Flask code now includes:

`src/gymchallenge/runtime_config.py`

This supports runtime configuration access outside Flask app context, including:

- Configured runtime timezone
- Configured admin name

Examples:

- CLI runtime
- Demo data generation
- Future non-Flask operational tooling

## Customer-Specific Configuration Rule

Customer-specific values must come from configuration, not from hardcoded route/service/template logic.

Current customer-configurable values include:

- `CHALLENGE_NAME`
- `GYM_NAME`
- `ADMIN_NAME`
- `GYM_TIMEZONE`
- `SECRET_KEY`

The standard source is:

`instance/config.py`

For hosted deployment, environment override is preferred where appropriate, especially for `SECRET_KEY`.

## Current UI Routes

### Admin Routes

- `/admin`
- `/admin/participants`
- `/admin/memberships`
- `/admin/submissions`
- `/admin/corrections`
- `/admin/cycles`
- `/admin/reports`
- `/admin/system`
- `/admin/history`

### Participant Routes

- `/submit`

## Current Repaired Behavior Highlights

The post-alpha repair cycle introduced important UI/runtime changes:

- Invalid submission-window protection in the submit route
- Administrative corrections restricted to completed score days within cycle and historical membership eligibility boundaries
- Corrections page score-day filtering flow
- Shared CLI and UI correction validation and persistence
- Administrative correction validation errors displayed through Flask flash messages
- append-only administrative correction history
- Archived participants excluded from normal leaderboard export paths
- active-cycle leaderboard reporting includes completed days and valid current score-day participation without premature missed-day penalties
- Submit success feedback includes recorded timestamp
- Admin submissions now expose score day and better timestamp sorting
- Runtime timezone behavior is configured, not hardcoded
- admin/runtime actor identity is now config-driven
- Shared UI and CLI submission validation and persistence
- Automatic lifecycle reconciliation during participant access
- Multiple inactivity and reactivation periods within a cycle
- Chronological lifecycle catch-up after periods without access
- Idempotent automatic membership event persistence
- Reconciled membership state before administrative display
- Reconstructed lifecycle history in leaderboard computation
- Historical membership eligibility enforced during submissions

## Chronological Administrative Display Ordering

Administrative submission, correction, and history views use the
shared `timestamp_sort_key()` helper in `timestamp_sort.py`.

The helper normalizes timezone-aware timestamps to UTC before
chronological comparison.

Full timestamp precision is retained for sorting independently
of human-readable display formatting.

Correction records with identical creation instants are displayed
in last-appended-first order, consistent with correction precedence.

Display sorting and filtering do not modify persisted records.

## Cycle Creation and Membership Enrollment

Administrative cycle creation and membership enrollment delegate
validation and persistence to their respective shared backend services.

The cycle creation form receives its minimum year and earliest
start date from the configured gym timezone.

Client-side JavaScript synchronizes the selected cycle year,
start date, and end date. Backend validation remains authoritative.

The administrative membership page maintains separate cycle
collections for:

- Historical and operational membership filtering.
- New membership enrollment.

All retained cycles remain available through membership filters.
Only planned and active cycles appear in the enrollment dropdown.

Participant submission context uses shared active-cycle selection.
Ambiguous active-cycle authority disables submissions and produces
an administrative integrity error without persisting affected records.

## Membership Lifecycle Integration

The Flask UI delegates lifecycle processing to:

`src/gymchallenge/lifecycle_service.py`

Routes do not independently implement automatic inactivity detection or automatic reactivation rules.

### Participant Submission Page

`/submit`

Access during an active cycle triggers lifecycle reconciliation.

Successful submissions also trigger reconciliation so that eligible inactive members can be automatically reactivated.

Temporarily inactive members remain eligible for submission when their underlying membership and submission timing permit participation.

Participants who have departed a cycle are excluded from submission choices after their departure timestamp.

Archived participants are excluded from normal submission choices.

### Administrative Membership Page

`/admin/memberships`

Started cycles are reconciled before membership status is loaded for display.

This includes active and closed cycles, allowing historical catch-up without generating transitions outside eligible cycle boundaries.

Planned cycles are excluded from lifecycle processing.

### Administrative Reporting

`/admin/reports`

The route delegates report generation to the shared backend report service.

The selected cycle is reconciled before leaderboard generation.

UI and CLI reports use identical backend scoring and membership lifecycle rules.

### Deferred Administrative UI Capabilities

The backend and CLI support administrative inactivity and reactivation events with required reasons.

Equivalent administrative membership-state controls are deferred UI work.

Historical membership event visibility within the admin history page remains deferred.

### Execution Boundary

Current UI-triggered reconciliation is part of the local runtime execution model.

Independent scheduled lifecycle processing will be addressed during the hosted transition under HT-001.

## Storage Model

The current build still uses local JSON runtime storage.

Examples include:

- `participants.json`
- `memberships.json`
- `membership_events.json`
- `submissions.json`
- `corrections.json`
- `cycles.json`
- `system_events.json`

This remains a local-runtime data model for current QA and repair validation.

## Future Hosting Direction

The current architecture is still compatible with a future migration path such as:

```text
Flask UI
↓
API / service layer
↓
database-backed persistence
```

The current build remains focused on local repair and validation. Hosted deployment is deferred until the defects discovered during the v1.2 acceptance trial are repaired and the system passes another successful validation cycle.

## Guardrails Going Forward

For future changes:

- Do not hardcode customer identity in route/template logic
- Do not hardcode runtime timezone assumptions
- Prefer config-first design for reusable client products
- Keep routes thin
- Keep display shaping in services
- Keep core rules in backend/domain logic
- Add regression tests for live request paths when UI behavior is repaired
