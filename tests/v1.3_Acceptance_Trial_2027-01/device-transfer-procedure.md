# Gym Challenge AT-2027-01 — Cross-device continuity

**Source:** Pop Box. **Destination:** FIREBALLSLAB. **Target:** Jan 14 before Day 12 opening at 20:00 Europe/Berlin. The exact transfer time depends on travel. Transfer the same frozen build and state; never start a new trial or reset the dataset on the laptop. Synthetic disposable Day 11 handover passed on December 31, 2026: Pop Box Python 3.10.12 → FIREBALLSLAB Python 3.12.3, runtime pins and all 16 manifest entries matched, both Day 11 CSVs byte-identical, Days 12–14 and final history passed. This rehearsal used the earlier development commit; actual trial transfer and final candidate verification remain pending.

## Preconditions

- Record final frozen full commit and the dependency versions/Python version on both devices. Sync source before departure, checkout the frozen commit (do not pull a newer revision during trial), verify source clean. Install dependencies from checked-in requirements into the receiving virtual environment; do not copy the virtualenv between machines.
- Set up local run configuration according to docs/operations.md. Verify required values (gym timezone Europe/Berlin, gym name, challenge name, admin actor, secret) without printing the secret. Keep private config local and access restricted. If environments differ in Python minor version, document and verify the receiving version separately; declared runtime dependency versions must match. Additional development-package differences are informational provided dependency and application validation pass.
- Prepare trusted encrypted storage or authenticated private transfer (e.g. encrypted external drive or SSH over a trusted network). Never use public Git, unencrypted cloud sharing, or send private configuration to an AI auditor. Maintain current backups of both machines' pre-existing data/configuration.
- Target a stable checkpoint: after final Day 11 actions, ideally after Jan 14 noon and before 20:00. If travel requires earlier transfer, finish scheduled Day 11 submissions first, freeze source and transfer before travel; complete the Day 11 noon checkpoint on laptop instead. Avoid comparing reports across noon/opening cutoffs. If crossed, independently verify the expected natural changes, not byte equality across unequal evaluation periods.

## Pop Box — source capture
1. Save the workbook working copy, daily evidence, report files, defect log and schedule. Capture the latest include-inactive and default report at stable cutoff, noting actual clock and score day (if Day 11 is still pending, mark it as such). Do not pretend Day 11 is complete early.
2. Stop UI with Ctrl+C. Confirm no runner/other writer remains. Do not restart on Pop Box during transfer or afterwards unless the controlled reverse-handover procedure is used.
3. From the repo root, run the following to stage a private handover directory (it contains private configuration; keep permissions restricted). It assumes the default seven JSON paths and instance/config.py used by this trial. Set actual evidence path if it differs. Do not include any unrelated secrets/history.
```bash
(
  set -euo pipefail
  umask 077
  STAGE="$HOME/gym-challenge-trials/AT-2027-01-handover-$(date +%Y%m%d-%H%M%S)"
  test ! -e "$STAGE"
  mkdir -p "$STAGE/data" "$STAGE/instance"
  test -z "$(git status --porcelain)"
  git rev-parse HEAD > "$STAGE/commit.txt"
  python --version > "$STAGE/python-version.txt"
  python -m pip freeze | sort > "$STAGE/dependencies.txt"
  python tests/v1.3_Acceptance_Trial_2027-01/verify-runtime-dependencies.py requirements.txt > "$STAGE/runtime-dependencies.txt"
  python -m pip check
  for name in cycles participants memberships submissions corrections membership_events system_events; do
    cp -p "data/$name.json" "$STAGE/data/"
    python -m json.tool "$STAGE/data/$name.json" >/dev/null
  done
  cp -p instance/config.py "$STAGE/instance/config.py"
  chmod 600 "$STAGE/instance/config.py"
  # The evidence folder should contain working trial files only.
  cp -a "$HOME/gym-challenge-trials/AT-2027-01" "$STAGE/evidence"
  chmod -R go-rwx "$STAGE"
  (
    cd "$STAGE"
    find data instance evidence -type f -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
    sha256sum commit.txt python-version.txt dependencies.txt runtime-dependencies.txt >> SHA256SUMS
    sha256sum -c SHA256SUMS
  )
  printf 'Private staging directory: %s\n' "$STAGE"
)
```
Keep the manifest private because it covers config and evidence. The directory itself is not encrypted. Create an encrypted
archive before transferring it. Use the following verified
procedure for the planned USB handover:

```bash
(
  set -euo pipefail
  umask 077

  read -r -p "Source staging directory: " STAGE
  test -d "$STAGE"
  (cd "$STAGE" && sha256sum -c SHA256SUMS)

  ARCHIVE="${STAGE}.tar.gz.gpg"
  test ! -e "$ARCHIVE"

  export GPG_TTY="$(tty)"

  tar -C "$STAGE" -czf - . |
    gpg --symmetric --cipher-algo AES256 --output "$ARCHIVE"

  sha256sum "$ARCHIVE"
  echo "Encrypted transfer archive: $ARCHIVE"
)
```

Use a strong unique passphrase. Transfer only the encrypted
archive using the trusted transfer medium. Do not store
the passphrase in the archive, Git repository or USB drive.
Retain and protect the original staging copy as appropriate. Keep source snapshot read-only/offline. Record the handover time, source commit and prior report evidence.

## FIREBALLSLAB — destination verification and install
1. Keep UI stopped. Receive the entire private folder outside Git. Verify transfer integrity **before** changing data:
```bash
(
  set -euo pipefail
  umask 077

  read -r -p "Received encrypted archive: " ARCHIVE
  test -f "$ARCHIVE"

  mkdir -p "$HOME/gym-challenge-trials"

  RECEIVED="$(mktemp -d "$HOME/gym-challenge-trials/received-handover.XXXXXX")"

  export GPG_TTY="$(tty)"

  gpg --decrypt "$ARCHIVE" |
    tar -xzf - -C "$RECEIVED"

  (cd "$RECEIVED" && sha256sum -c SHA256SUMS)

  echo "Verified receiving directory: $RECEIVED"
)
```

Set the receiving staging path for subsequent operations:

```bash
read -r -p "Verified receiving directory: " STAGE
```
If any path/hash fails, stop and retransmit from the unchanged source.
2. In the receiving repo activate the local venv and pin the frozen source revision. Run git status, git rev-parse HEAD, python --version, python -m pip freeze and python -m pip check. Compare declared runtime dependencies exactly:
```bash
test "$(git rev-parse HEAD)" = "$(cat "$STAGE/commit.txt")"
test -z "$(git status --porcelain)"
RUNTIME_INVENTORY="$(python tests/v1.3_Acceptance_Trial_2027-01/verify-runtime-dependencies.py requirements.txt)" &&
diff -u "$STAGE/runtime-dependencies.txt" <(printf '%s\n' "$RUNTIME_INVENTORY") &&
python -m pip check
```
Record any Python version difference; run the complete automated suite on the frozen candidate in the receiving runtime before live resumption. Do not modify the audited build to resolve a mismatch during the trial. Stop on a commit mismatch, manifest failure, runtime dependency
mismatch or failed dependency check; repair the environment,
not the program. Compare full installed-package inventories
for diagnostics without requiring unrelated development
packages to match. This contract was verified during the
December 31, 2026 cross-device rehearsal.
3. Preserve laptop's pre-existing runtime/config in a new private backup before installing. Verify seven incoming files and config exist; if destination evidence folder already exists use a new location for the transferred working copy and preserve previous folder. With both servers stopped:
```bash
(
  set -euo pipefail
  umask 077
  BACKUP="$HOME/gym-challenge-trials/laptop-before-$(date +%Y%m%d-%H%M%S)"
  test ! -e "$BACKUP"
  (cd "$STAGE" && sha256sum -c SHA256SUMS)
  test "$(git rev-parse HEAD)" = "$(cat "$STAGE/commit.txt")"
  test -z "$(git status --porcelain)"
  mkdir -p "$BACKUP/data" "$BACKUP/instance" data instance
  for name in cycles participants memberships submissions corrections membership_events system_events; do
    if [[ -f "data/$name.json" ]]; then
      cp -p "data/$name.json" "$BACKUP/data/"
    fi
  done
  if [[ -f instance/config.py ]]; then
    cp -p instance/config.py "$BACKUP/instance/"
  fi
  # Do not install if the evidence destination already exists.
  DEST="$HOME/gym-challenge-trials/AT-2027-01"
  test ! -e "$DEST"
  for name in cycles participants memberships submissions corrections membership_events system_events; do
    cp -p "$STAGE/data/$name.json" "data/$name.json"
    cmp "$STAGE/data/$name.json" "data/$name.json"
    python -m json.tool "data/$name.json" >/dev/null
  done
  cp -p "$STAGE/instance/config.py" instance/config.py
  chmod 600 instance/config.py
  cmp "$STAGE/instance/config.py" instance/config.py
  cp -a "$STAGE/evidence" "$DEST"
  chmod -R go-rwx "$DEST"
  echo "Verified state installed; private prior laptop backup: $BACKUP"
)
```
If installation fails partway, leave UI stopped and restore the preserved previous laptop state or reattempt only from the verified source package after diagnosing the error. No operation on Pop Box data is needed. Do not merge JSON by hand.
4. With UI stopped, run `python -m src.main cycle show --cycle-id winter27`. Compare window/timezone. Start supported local UI launcher; after laptop wake compare Gym Local Time with a trusted clock/phone before entering scores. Stop and resolve discrepancies without changing the application. Inspect date/time display, participants, membership states, submissions, corrections and history. Export default and inclusive reports at same scoring phase if possible; compare with source CSV, otherwise reconcile the expected elapsed scoring changes against the independent workbook. Normal on-access lifecycle reconciliation may produce legitimately due events after the copied snapshot. No duplicates or lost history.
5. Designate laptop as sole authoritative writer only after checks pass. Preserve Pop Box snapshot; mark source suspended. Resume UI workflow, record Day 12 submissions on laptop, continue daily backups. A second transfer back uses the same process with direction reversed, never a merge. If laptop fails, stop all writes; choose newest verified backup, compare actual expected records, document any gaps and obtain owner decision before resuming. A lost/duplicated score or uncertain integrity may invalidate the trial.

## Handover checkpoint (manual)
| Check | Result / reference |
|---|---|
| Original freeze SHA & clean source verified on both | |
| Device/Python/dependencies compared, pip check and full frozen-build suite passed | |
| Laptop gym-local clock checked against trusted clock after wake | |
| All writers stopped during capture/install | |
| Incoming SHA-256 manifest passed | |
| Previous destination dataset and private config backed up | |
| Seven JSON files byte-identical at install | |
| Private config copied byte-identical, no public transfer | |
| Evidence/workbook folder copied | |
| Configured timezone and cycle boundaries match | |
| Report comparison at same cutoff or documented natural progression | |
| No duplicate events, all historical records preserved | |
| Source suspended; laptop sole authoritative writer | |
| Handover time (Europe/Berlin) and checkpoint (pending/closed) | |
| Tester outcome and deviations | |
