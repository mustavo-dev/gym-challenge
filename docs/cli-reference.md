# CLI reference

Developer/owner command reference for the local application. Run from the repository root with the virtual environment active and the UI stopped. See [operations](operations.md) for local safety and [requirements](requirements.md) for shared validation/scoring contracts.

```bash
python3 -m src.main --help
```

Append `--help` to any command for its arguments. The commands below use illustrative identifiers and dates; use eligible dates/IDs for your dataset.

## Cycle

```bash
python3 -m src.main cycle create \
    --season winter --year 2027 --start 2027-01-04 --end 2027-01-17
python3 -m src.main cycle list
python3 -m src.main cycle show --cycle-id winter27
```

Creation requires season (spring/summer/fall/winter), year, start and end. Show displays ID, name, dates, derived status, active window and summary counts (participants, submissions, events). See [cycle requirements](requirements.md#cycles).

## Participant

```bash
python3 -m src.main participant add --first Luke --last Walker
```

Both names are required. The generated participant ID is used by subsequent operations.

## Membership

```bash
python3 -m src.main membership add \
    --cycle-id winter27 --participant-id walker-luke-01
```

Both identifiers required. See [membership eligibility](requirements.md#membership-eligibility).

Manual lifecycle state changes:

```bash
python3 -m src.main membership deactivate \
    --cycle-id winter27 --participant-id walker-luke-01 \
    --effective-day 2027-01-08 --reason "Administrative reason"
python3 -m src.main membership reactivate \
    --cycle-id winter27 --participant-id walker-luke-01 \
    --effective-day 2027-01-10 --reason "Administrative reason"
```

All arguments are required; effective days and reasons must satisfy the [lifecycle contract](requirements.md#membership-lifecycle).

## Submission

```bash
python3 -m src.main submission add \
    --cycle-id winter27 --participant-id walker-luke-01 --points 4
```

Cycle ID, participant ID and points are required. Optional `--submitted-at` is an ISO 8601 timezone-aware timestamp; it defaults to the current runtime timestamp. For historical entry:

```bash
python3 -m src.main submission add \
    --cycle-id winter27 --participant-id walker-luke-01 --points 4 \
    --submitted-at "2027-01-06T21:00:00+01:00"
```

Use a timestamp eligible under the configured timezone, not a future instant. Successful submission triggers reconciliation using the current evaluation timestamp. If reconciliation subsequently fails, the command retains its successful exit status and issues a separate warning. Do not resubmit. See [submission requirements](requirements.md#submissions).

## Correction

```bash
python3 -m src.main correction add \
    --cycle-id winter27 --participant-id walker-luke-01 \
    --score-day 2027-01-08 --points 2 --reason "Correct recorded score"
```

All five arguments are required. Corrections use the same validation, precedence and historical scoring behavior as the UI; see [administrative corrections](requirements.md#administrative-corrections).

## Report

```bash
python3 -m src.main report --cycle-id winter27
python3 -m src.main report --cycle-id winter27 --include-inactive
```

Cycle ID required; inactive inclusion is optional. Writes `exports/leaderboard_<cycle_id>.csv`. See [report requirements](requirements.md#leaderboard-reports) for periods, visibility, scoring and CSV columns.

## System

### Reconcile lifecycle

```bash
python3 -m src.main system reconcile-lifecycle --cycle-id winter27
```

The specified cycle must exist and be active or closed. The command reconstructs eligible history through the current evaluation timestamp; no date-range arguments are needed. Replaces the retired separate automatic inactivity/reactivation commands. See [membership lifecycle](requirements.md#membership-lifecycle).

### Generate demo data (developer only)

```bash
python3 -m src.main system generate-demo-data \
    --cycle-id demo26 --from-day 2026-03-01 --to-day 2026-03-14 \
    --participants 30 --seed 42 --miss-rate 0.2 \
    --output-dir /tmp/gym-challenge-demo26
```

Required: `--cycle-id`, `--from-day`, `--to-day`, `--output-dir`.

Optional: `--participants` (30), `--seed` (42), `--miss-rate` (0.2). Generates all seven files with deterministic synthetic participants and cycle-relative, timezone-aware timestamps. The destination must be new, have an existing parent, not be a symbolic link and not be inside runtime data. See [developer-only maintenance](operations.md#developer-only-maintenance).

### Reset dataset (developer only)

**Destructive — stop the application first.** Review [backup and recovery instructions](operations.md#data-maintenance-and-recovery).

```bash
python3 -m src.main system reset-dataset \
    --confirm RESET \
    --backup-dir /tmp/gym-challenge-pre-reset-backup
```

Both arguments are required. Confirmation must be exactly `RESET`. The backup directory must be new, outside runtime data and not a symbolic link. Never run this command against a dataset you intend to retain without the required backup and deliberate reset decision.

### `system repair-archive-state`

Developer-only maintenance command for recovering a participant's
archival state following an interrupted archive or restoration operation.

Required arguments:

- `--participant-id` — Affected participant identifier.
- `--event-id` — Latest independently verified archival event identifier.
- `--confirm` — Must be exactly `REPAIR`.
- `--backup-dir` — New backup directory outside the runtime data directory.

Example:

```bash
python3 -m src.main system repair-archive-state \
    --participant-id smith-john-01 \
    --event-id sys_example \
    --confirm REPAIR \
    --backup-dir "$HOME/gym-challenge-archive-recovery"
```
