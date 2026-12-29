# Gym Challenge — System Architecture (Overview)

This document provides a high-level overview of the gym-challenge
application for readers who need to understand its overall structure.

Implementation-level details are documented in
[Developer Architecture](architecture_developer.md).

Flask-specific responsibilities and request flows are documented in
[UI Architecture](ui-architecture.md).

## Summary

The application is organized into five logical layers:

1. Interface layer.
2. Application service layer.
3. Domain logic layer.
4. Storage layer.
5. Persistent data layer.

Both the CLI and Flask UI use shared backend services and domain rules.

Business logic must not be independently implemented within individual application interfaces.

## Architecture

```text
                     Gym Challenge
                           |
              +------------+------------+
              |                         |
              v                         v
             CLI                     Flask UI
              |                         |
              +------------+------------+
                           |
                           v
                Shared Application Services

                    Cycle Service
                    Membership Service
                    Submission Service
                    Correction Service
                    Lifecycle Service
                    Report Service
                           |
               +-----------+-----------+
               |                       |
               v                       v
          Domain Logic            Storage Helpers

          Scoring Rules           JSON Read / Write
          Cycle Timeline          Event Persistence
          Membership Eligibility  Record Operations
          Lifecycle Evaluation    Identity Generation
          Membership Timeline
               |                       |
               +-----------+-----------+
                           |
                           v
                   Persistent Runtime Data

                   participants.json
                   memberships.json
                   membership_events.json
                   submissions.json
                   corrections.json
                   cycles.json
                   system_events.json
                           |
                           v
                     Report Exports
                   Leaderboard CSV Files
```

## Configuration

Customer identity, administrative identity, and runtime timezone behavior are configuration-driven.

The primary customer-specific configuration source is:

`instance/config.py`

Configuration remains separate from challenge runtime data.

## Membership Lifecycle

The shared lifecycle implementation reconstructs automatic inactivity and reactivation chronologically using valid participation history, membership eligibility, cycle boundaries, administrative events, and evaluation time.

Both application interfaces use the same lifecycle service.

Repeated reconciliation does not create duplicate automatic membership events.

## Local Execution

The current implementation uses local JSON persistence and access-driven lifecycle reconciliation.

Independent scheduled reconciliation and database-backed persistence remain part of the future hosted transition.

The local implementation must pass acceptance testing before hosted deployment preparation proceeds.
