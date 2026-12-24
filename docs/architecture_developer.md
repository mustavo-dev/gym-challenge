# Gym Challenge — Developer Architecture

This document describes the internal structure of the project for developers.


## Architectural Principles

The project follows a layered structure.

**CLI Layer**

Handles command parsing and user interaction.

**Application Service Layer**

Coordinates domain validation and persistence for application
operations shared by the CLI and Flask UI.

Shared services prevent runtime entry points from independently
implementing business rules or record persistence.

**Domain Logic Layer**

Contains all business rules:

- scoring
- participation rules
- cycle logic
- membership timelines
- automation rules

**Storage Layer**

Handles reading and writing JSON data.

**Data Layer**

Local JSON files provide persistence.

## UI Integration Rule

CLI and UI entry points must delegate authoritative business
validation to the domain logic layer.

Where a shared application service exists, both entry points
must use that service to coordinate validation and persistence.

Entry points remain responsible for parsing user input, obtaining
runtime configuration, loading required context, and presenting
results or validation errors.

Business rules must not be independently duplicated across
CLI and UI entry points.

┌─────────────────────────────────────────────────────────────┐
│                        CLI ENTRYPOINT                       │
│                         src/main.py                         │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     COMMAND FUNCTIONS                       │
│ participant / membership / submission / correction / cycle │
│ report / system apply-auto-inactive / auto-reactivate      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                     DOMAIN / RULES LAYER                    │
├─────────────────────────────────────────────────────────────┤
│ scoring_engine.py                                           │
│   - compute_daily_scores                                    │
│   - build_leaderboard                                       │
│   - detect_auto_inactive                                    │
│   - apply_auto_inactive                                     │
│   - reactivate_member                                       │
│                                                             │
│ membership_timeline.py                                      │
│   - build_active_day_map                                    │
│                                                             │
│ reactivation_ops.py                                         │
│   - detect_auto_reactivate                                  │
│                                                             │
│ cycle_timeline.py                                           │
│   - cycle_window_start / cycle_window_end                   │
│   - cycle_status                                            │
│   - cycle_overlaps_existing                                 │
│                                                             │
│ cycle_rules.py / scoring_time.py                            │
│   - score_day rules                                         │
│   - check-in window rules                                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      STORAGE HELPERS                        │
├─────────────────────────────────────────────────────────────┤
│ storage_json.py                                             │
│ storage_ops.py                                              │
│ participant_ops.py                                          │
│ cycle_ops.py                                                │
│ cycle_store.py                                              │
│ membership_store.py                                         │
│ membership_event_ops.py                                     │
│ membership_event_store.py                                   │
│ system_event_ops.py                                         │
│ id_ops.py                                                   │
│ data_paths.py                                               │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                         DATA FILES                          │
├─────────────────────────────────────────────────────────────┤
│ data/participants.json                                      │
│ data/memberships.json                                       │
│ data/submissions.json                                       │
│ data/corrections.json                                       │
│ data/membership_events.json                                 │
│ data/cycles.json                                            │
│ exports/*.csv                                               │
└─────────────────────────────────────────────────────────────┘

## Shared Submission and Correction Services

The submission and administrative correction workflows use shared
application services to ensure consistent behavior across the CLI
and Flask UI.

```text
CLI / Flask UI
      |
      v
Application Service
      |
      +--> Domain Validation
      |         |
      |         +--> Shared Scoring Rules
      |         +--> Membership Eligibility
      |         +--> Cycle and Scoring Time Rules
      |
      v
Storage Helpers
      |
      v
JSON Runtime Data
```

### Submission Workflow

- `submission_ops.py` provides submission validation.
- `submission_service.py` coordinates submission validation
  and persistence.
- `record_submission()` is the shared submission entry point.

### Administrative Correction Workflow

- `correction_ops.py` provides administrative correction validation.
- `correction_service.py` coordinates correction validation
  and persistence.
- `record_correction()` is the shared correction entry point.
- `CorrectionValidationError` provides structured validation errors.

Correction validation occurs before correction storage access,
ID generation, or record persistence.

### Shared Scoring Rules

`scoring_rules.py` contains reusable scoring validation rules.

`daily_points_in_range()` enforces the inclusive daily points
range of -3 through 5 for both submissions and corrections.

### Import and Testing Conventions

Imports should normally be declared at module level unless a
specific dependency or runtime requirement justifies a local import.

Unit tests must patch dependencies where they are looked up by
the code under test.
