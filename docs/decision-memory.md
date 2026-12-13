# Decision memory

A brief is a recommendation. A decision records what someone actually chose.
AlphaDiff keeps each project's confirmed choices and later observations in
`.alphadiff/decisions/`. No account, API call, server or model is needed to use
the CLI. Examples below use the current project. Pass `--project /path/to/project`
to target a different checkout.

## Use the local journal

```sh
python scripts/serve.py --project . --memory
```

Open the local journal from the workbench or visit `http://127.0.0.1:4173/memory`.
Record a decision, find a previous choice by its wording, or filter for due
reviews. A review can happen early when evidence changes. Choose **Continue**
or **Adjust** and a later review date to keep the question open. Choose
**Complete** or **Stop** to close it. To reconsider a closed decision, create
another entry with the prior ID as its source.

![A fictional notebook project deciding whether to sync in the background](../assets/decision-memory.png)

## From a brief to a result

Try `python scripts/serve.py --demo` to use the example in a temporary
directory. Stop the server with Ctrl+C to discard its entries. For real work,
open `python scripts/serve.py --project /path/to/project --report` after
your agent writes the brief. Choose **Record decision** on the recommendation
or **Record from brief** in the journal. Edit the draft, then save. The journal
checks the brief again on save. If a cited line has changed, refresh the
evidence. Existing records remain available even when that check fails.

For a [local repair](report.md#local-fixes), you can also run
`python scripts/memory.py adopt start` before editing the file. Use the
actual Fix ID. A fix defaults to review today. Once you rerun the original
steps, use **Add review** to save what changed and any remaining problem.
Keep a failed check open if there is more work. Only record results observed.

## Record a choice from a conversation

For example, a fictional notebook project could choose to test manual sync
before using background data. The dates below illustrate a historical decision.

```sh
python scripts/memory.py add \
  --date 2025-05-01 --review-on 2025-05-15 \
  --question "Should we sync notes in the background?" \
  --decision "Ship manual sync first." \
  --why "Background uploads can surprise people on metered connections." \
  --expected "Three testers can sync without a walkthrough." \
  --revisit "Two independent reports of lost edits." \
  --source notes/sync.md
```

Alternatively, after approving a specific experiment in a brief, use its
`focus.decision_id` and choose a review date. For example, if the current
project's authored report contains the ID `handoff`, run the following after replacing
`YYYY-MM-DD` with the date you want to review it.

```sh
python scripts/memory.py adopt handoff --lang en --review-on YYYY-MM-DD
```

`adopt` requires a [strict report](report.md). It copies the plan, local gap,
time budget, expected result, stop condition and citation into a new record.
The record survives replacement of the report or snapshot. For a hold or a
decision reached without a report, use `add`. Generating a brief, checking a
box or copying a task never writes a decision.

## Recall and review

Use the ID printed by `add` or `adopt`. In a fresh project the first is
`AD-0001`. Both CLI and UI sort by next review date, then ID. Due means the
current review date is today or earlier. Dates use the local server or CLI
calendar. The list is evaluated on demand, with no background notifications.

```sh
python scripts/memory.py list --due
python scripts/memory.py list --search sync --json
python scripts/memory.py show AD-0001
python scripts/memory.py review AD-0001 --date 2025-05-15 \
  --status adjust --next-review 2025-05-22 --effort "45 minutes" \
  --outcome "Only one tester found the button. Move it beside the note title."
```

`list --as-of YYYY-MM-DD` changes the due-date comparison for current records.
It does not rewind the journal. Every review needs an observed result. Use
`--json` to give an agent structured records. The original question, expectation
and date remain intact. Reviews get separate numbered files.

## Privacy and backups

- Every decision file is plain text on this machine. AlphaDiff creates a local
  ignore rule in the decision directory. Verify Git settings in existing projects.
  Do not put secrets in entries. Terminal arguments can remain in shell history.
- The journal is accessible only through the loopback workbench. Other processes
  on the machine may access it. Keep the workbench on a trusted computer.
- Standard brief and workbench exports exclude the journal. Any excerpts you
  manually add to a report are part of that report.
- `python scripts/memory.py export --lang zh` explicitly creates or refreshes
  `.alphadiff/decisions/index.html`. This private, read-only snapshot contains
  **all** decisions and reviews for that project, including closed entries.
  It can be read offline. Run the command again after a new review.
- A Git clone does not carry private decisions. Copy the whole decision directory,
  including its hidden ignore file, to an empty destination when changing machines.
  Keep all `AD-*.json` files together and avoid merging two journals by filename.
  For writing, use a local filesystem with hard-link support.
