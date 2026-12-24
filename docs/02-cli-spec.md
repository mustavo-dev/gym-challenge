# CLI Spec (M1 MVP)

## cycle

- `cycle create --season <spring|summer|fall|winter> --year <YYYY> --start <YYYY-MM-DD> --end <YYYY-MM-DD>`
- `cycle list`

### Cycle Rules

- Creating a future cycle is allowed
- Cycle status is automatically derived from dates and scoring window
- A cycle cannot be created if its active window overlaps an existing cycle's active window
- Only one cycle may be active at a time

### cycle show

Displays detailed information about a specific cycle.

Example:

python3 -m src.main cycle show --cycle-id fall26

Output includes:

- cycle_id
- name
- start_day
- end_day
- derived cycle status (planned | active | closed)
- cycle active window
- summary counts (participants, submissions, events)

This command is intended for administrative inspection and debugging.

### Future CLI Commands

The following commands are planned for later implementation:

- `cycle show --cycle-id <id>`

## participant

* participant add --name "Last, First"
* participant list
* participant deactivate --name "Last, First"

## member

* member add --cycle-id ... --name "Last, First"
* member remove --cycle-id ... --name "Last, First"
* member list --cycle-id ...

### Membership State Changes

Membership commands create historical events.

Examples:

membership deactivate
membership reactivate

These commands do not overwrite previous status information.
Instead they create a **membership event** which becomes part of the participant's historical timeline.

Automatic system actions (auto-inactive or auto-reactivation via submission) also create events.

## checkin

* checkin record --cycle-id ... --name "Last, First" --points N \[--at "YYYY-MM-DDTHH:MM"]
* checkin import --cycle-id ... --csv path.csv

## admin

* admin reactivate --cycle-id ... --name "Last, First" [--effective-day YYYY-MM-DD] --reason "..."
* admin apply-auto-inactive --cycle-id ... --through YYYY-MM-DD

## correction

### correction add

Records an administrative score correction.

```bash
python3 -m src.main correction add \
    --cycle-id <id> \
    --participant-id <id> \
    --score-day YYYY-MM-DD \
    --points N \
    --reason "..."
```

All five arguments are required.

### Correction Rules

- The specified cycle must exist.
- The participant must belong to the specified cycle.
- The score day must fall within the cycle date range and the
  participant's historical membership eligibility period.
- The scoring window for the requested score day must have closed.
- Replacement points must be between -3 and 5, inclusive.
- A nonblank administrative reason is required.

Historically eligible score days may be corrected regardless of
the participant's current inactive status.

Corrections are appended as new records without modifying original
submissions or previous correction records.

The latest correction takes precedence during score computation.

The correction creation timestamp and admin identity are obtained
from runtime configuration and configured timezone behavior.

The CLI uses the same correction validation and persistence
service as the Flask admin UI.

Invalid corrections are rejected before correction persistence.

## report

* report leaderboard --cycle-id ... --from YYYY-MM-DD --to YYYY-MM-DD
* report export --cycle-id ... --from ... --to ... --out out/leaderboard.csv
* report whatsapp --cycle-id ... --from ... --to ...
