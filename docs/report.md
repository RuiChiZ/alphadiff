# Writing a decision brief

The agent writes `.alphadiff/report_data.json` inside the project. Run
`python scripts/build_report.py --project /path/to/project --strict` from the
AlphaDiff checkout. Open the resulting `alphadiff-report.html` locally.

Read the [complete example](../examples/report_data.json) alongside its
[curated snapshot](../examples/latest_signals.json). The example compares the
[v0.3 report](https://github.com/RuiChiZ/alphadiff/blob/5c387ea9a72d6f0255db4a89f4c26239f61d7aad/templates/report_app.html)
with a pinned Spec Kit README and two public issue excerpts. The experiment's
success threshold is a proposal. No participant results are implied.

## Local fixes

When a user is already blocked, reproduce the failure first. For example,
suppose a project's README tells users to run a removed entry point. Save
the following before changing the README. No watchlist or snapshot is needed.

```json
{
  "meta": {"project": "Notes", "title": "Can a newcomer start Notes?"},
  "executive_verdict": {"headline": "Fix the broken startup command."},
  "focus": {"decision_id": "start"},
  "decisions": [{
    "id": "start", "verdict": "Fix", "title": "Correct the quickstart",
    "our_gap": "The documented command exits 2. The old entry point is gone.",
    "local_path": "README.md", "local_anchor": "python obsolete_entry.py",
    "reproduce": "Follow the quickstart from a fresh checkout.",
    "plan": "Change the startup command to python main.py.",
    "success": "The documented command prints Ready and exits 0."
  }]
}
```

Set `focus.decision_id` to the first repair. Add other fixes to `decisions`.
Keep new experiments for a separate brief. A `Fix` uses local evidence
without a competitor claim or URL. Use a project-relative file path and
one complete source line that occurs exactly once after trimming whitespace.
The builder checks UTF-8 text files up to 2 MB inside the project, excluding
`.git` and `.alphadiff`. It calculates a one-based line number and removes
`local_anchor` from the HTML. File names, steps and other authored fields
are visible. Keep secrets out of every field.

Run `python scripts/serve.py --project /path/to/project --report` to open
the local brief. Record accepted repairs before editing the source, then
repeat the original checks and [record what happened](decision-memory.md).
Rebuild from current evidence after changes. The builder never runs commands
from a brief or asserts that a failure is reproducible.

## Smallest useful report

When evidence is insufficient, a hold can stand alone. This JSON works without a network connection.

```json
{
  "meta": {"project": "Notes", "title": "Should we add team workspaces?"},
  "executive_verdict": {"headline": "Wait. We have no reports of people sharing the same notebook."},
  "focus": {"decision_id": null, "revisit": "Reopen when two pilot teams independently need shared edits."},
  "decisions": []
}
```

For a trial, set `focus.decision_id` to the ID of the single active decision.
Use `Copy` for a proven pattern or `Counter` for a different approach. A
focused decision needs these fields.

| Field | What the reader needs |
| --- | --- |
| `id`, `verdict`, `title` | A unique stable string ID, Copy or Counter, and a short action |
| `competitor_move`, `url`, `cite_label` | An observation, a URL copied from the saved snapshot, and a short link label |
| `our_gap`, `local_path` | What happens today and the relevant project-relative path |
| `plan`, `timebox` | A reversible test and the time to spend |
| `success`, `stop` | A measurable reason to continue and a reason to stop |

For `Avoid` decisions use `plan` for the condition to revisit. Include the ID,
title, observation, gap, verdict and source. A hold can include exclusions.
Reports without `focus` retain the v0.3 summary and multi-select queue.

## Supporting evidence

- Narrative fields accept strings or `{"en":"…","zh":"…"}`. Use plain strings
  for IDs, names, statuses, verdicts, URLs and the original quote. Language
  switching only changes supplied translations and interface labels.
- `voice_of_customer` uses an exact substring of one issue title, body excerpt
  or comment excerpt at the same URL. Use `translation` for translated text.
  Older comments without a permalink use the parent issue URL.
- `capability_matrix` maps competitor names to cited cells. Document our side
  in `ours.note`. Status values are `leading`, `parity`, `partial`, `missing` and
  `pain`. Omit unknown cells. `stack_xray` and `appendix.raw_sources` are optional.
- `--strict` checks decision fields, cited competitor cells, quotes, external
  stack entries and appendix references against `latest_signals.json`. Repeated
  links count once per entry. The count says nothing about whether an inference
  is correct or whether a URL is still live. Only `Fix` verifies a local path.
  Check these yourself before sharing.
- Without `--strict`, missing matches are flagged. Without authored JSON,
  AlphaDiff can show a descriptive snapshot from collected signals and Markdown.
  Invalid JSON fails the build so it cannot silently replace a curated report.

## Collection limits

`fetch_signals.py` samples up to 25 recent commits before filtering and six
releases per target. Commits and releases use a date window with possible
overlap on the boundary. Open issues, comments, top-level files and manifest
excerpts are snapshots. GitHub issue search favors reactions and Gitee samples
recently updated issues. A missing entry may have dropped off a page. The
collector does not infer closure or deletion from absence. HN search is
optional and best effort.

`changes` compares URLs against the last successful scan for the same platform
and repository. It tracks first appearances of commits, releases, issues,
pulls and HN stories, plus changes to issue titles, body excerpts, comment
counts or update dates. A partial forge fetch returns exit code 1, writes
`partial_signals.json` and preserves the previous snapshot and cursors.
`--update-cursor` rewrites supported watchlist fields after successful collection.
For hand-edited YAML, update dates manually to preserve comments.

## Privacy

Local scans read README text, root filenames, dependency lists and Git remote
information. The collector sends repository queries to the configured APIs.
`GITHUB_TOKEN`, `GH_TOKEN` or `gh auth token` and `GITEE_TOKEN` are optional.
Built-in credentials are limited to the default API bases. Review destinations
in unfamiliar watchlists. `--hn` sends each target name to Algolia.

Keep the raw directory and generated files out of version control unless
reviewed. A report embeds the authored JSON except for the local anchor fields. The optional
`python scripts/serve.py --project /path/to/project` editor can write files.
Use it only on a trusted local project. Its static export embeds project state,
including raw evidence, and should stay private.
