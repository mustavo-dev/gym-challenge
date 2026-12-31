# User guide

Participant and administrator workflows for the current local validation build. This guide describes how to operate the application; [requirements](requirements.md) defines scoring and validation rules. Authentication and public hosting are not yet implemented for customer use. See [operations](operations.md) for owner setup and safe local use.

## Participant: submit a daily score

Open `/submit` on the running application. Check the displayed gym timezone and gym-local time before submitting. The displayed time reflects the most recent page load.

1. Select your name from the eligible participants.
2. Enter your daily points and submit during the scoring window.
3. Check the success message and recorded timestamp. If rejected, read the message before retrying.

Scores are accepted from 20:00 until noon the following day in the configured gym timezone (see [score-day rules](requirements.md#score-days-and-scoring)). During the daily closed window, submission controls are disabled and the next opening time is displayed. Reload the page when the window opens.

An inactive member may still submit if otherwise eligible; a valid submission reactivates the membership. Archived or departed participants are not offered for ordinary submission.

If the application confirms that your score was recorded but warns
that membership status could not be updated, do not resubmit.
The recorded score is preserved and lifecycle reconciliation can
recover the membership state.

If the page says submissions are unavailable, contact the
administrator. Do not repeatedly submit or attempt to bypass
restrictions.

## Administrator: manage a challenge

Open `/admin` for the dashboard and navigation.

| Page | Purpose |
| --- | --- |
| `/admin/participants` | Create and review participants |
| `/admin/cycles` | Create cycles and review planned, active and historical cycles |
| `/admin/memberships` | Enroll participants; review membership state |
| `/admin/submissions` | Review recorded daily scores |
| `/admin/corrections` | Record and review score corrections |
| `/admin/reports` | Export a leaderboard |
| `/admin/system` | Archive or restore participants |
| `/admin/history` | Review administrative corrections and system events |

### Create participants and cycles

Create a participant using their first and last names. If two
different participants share the same first and last names,
include a middle initial in the First Name field to distinguish
them. For example:

- First Name: John A. | Last Name: Smith
- First Name: John B. | Last Name: Smith

If the middle initial does not sufficiently distinguish the
participants, use a full middle name or another distinguishing
name.

Duplicate recorded names are rejected, including names belonging
to archived participants. If an existing archived participant
returns, restore their original account through the System page
rather than creating another participant.

Create a cycle by selecting a season, year and start/end dates.
The year and earliest start date use the gym timezone; the start
must fall in the selected year and the end may extend into a
later year. Existing historical cycles remain available. Refer
to any validation message if cycle creation is rejected.

### Enroll participants

Open Memberships, select a planned or active cycle in the enrollment form, select an existing participant, and add the membership. Advance enrollment does not start scoring before the cycle begins.

To review membership status, use the separate filters, which also include historical cycles. Status is automatically reconciled during applicable access. Inactivity is not departure: eligible inactive participants remain able to submit. Manual lifecycle state changes are currently developer CLI operations, with equivalent administrative UI controls deferred.

### Review submissions and history

Submission rows show name, timestamp, score day, points and source. Choose participant and/or points filters and a sort order (newest, oldest, highest points, lowest points or alphabetical name).

History shows corrections and system actions, with newest-first/oldest-first ordering and supported event/participant filters. Corrections are shown newest first. Further membership lifecycle history visibility is deferred. Filtering/sorting does not alter recorded data.

### Correct a score

1. Open Corrections, select a completed score day, and click Load Eligible Participants.
2. Select a historically eligible participant. The loaded score day is read-only; to change it, select another date and reload eligible participants.
3. Enter the replacement score as a whole number from -3 through 5 and provide a nonblank reason.
4. Submit and confirm successful feedback/history.

Only eligible completed score days may be corrected. If a previous correction was wrong, record another correction rather than edit or delete the original. The latest applicable correction wins. A correction can change an inactive day's points but does not count as actual participation or reactivate someone. To see the total for a still-inactive participant, request an inactive-inclusive report. See [correction requirements](requirements.md#administrative-corrections) for the full contract.

### Archive or restore a participant

Open System, select the participant and use Archive or Restore. Confirm archival when prompted. Archival removes the participant from ordinary operational selections without deleting their records or changing cycle membership. Restoration returns ordinary visibility and resets the missed-day streak; it does not independently reactivate an inactive membership.

Archived participants remain selectable in the administrative history
filter and identifiable by the `[Archived]` label.

If an integrity error is reported, stop the affected operation and contact the developer/owner. Do not use archive/restore to conceal an inconsistency. Recovery instructions are in [operations](operations.md#data-maintenance-and-recovery).

### Export a leaderboard

Open Reports, select a started cycle and the leaderboard report type. Choose whether to include inactive participants, then generate/download the CSV.

Reports include applicable scores and corrections without premature
missed-day penalties.

Active-cycle reports exclude archived participants. Completed-cycle
reports retain historical participants regardless of subsequent
archival or restoration.

The inactive-participant option controls membership inactivity
independently of archival status.

Planned cycles cannot generate reports.

## Troubleshooting

| Situation | What to do |
| --- | --- |
| Participant missing | Check cycle, membership eligibility and archive status. Inactivity alone must not block an eligible submission. |
| Submission rejected | Check scoring time, points, selection and whether a score was already recorded. |
| Correction rejected | Check score day has closed, membership eligibility, points and reason. |
| Cycle or archive integrity warning | Stop affected operations and contact the owner; do not bypass the warning. |
| Unexpected report total | Review submission and correction history and membership status before requesting owner investigation. |

Developer-only demo generation and dataset reset are intentionally not ordinary customer admin workflows.
