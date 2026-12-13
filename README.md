# AlphaDiff

**What should you fix now, and which competitor updates can you skip?**

[简体中文](README.zh-CN.md) · [Try the demo](#try-it-offline) · [Install the skill](#use-it-in-your-project) · [Report format](docs/report.md) · [Contribute](CONTRIBUTING.md)

AlphaDiff helps your coding agent follow a real user task through **your code**.
If the task breaks, you get the failing steps, the file and line, and a way to
verify the fix. For an open product question, compare external evidence and
try one small experiment or wait. Record what you chose and what happened
so the next review starts there.

[![An AlphaDiff brief recommending a two-hour handoff experiment and deferring two features](assets/brief.png)](#try-it-offline)

## Try it offline

[Download the preview ZIP](https://github.com/RuiChiZ/alphadiff/archive/refs/heads/refine/first-brief.zip) or clone the preview branch below. The commands on this page use the version in [PR #1](https://github.com/RuiChiZ/alphadiff/pull/1). Once merged, you can omit `--branch refine/first-brief`.

Use Python 3.10+ and Git. The bundled demo needs no agent, API key or package install.

```sh
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git
cd alphadiff
python scripts/serve.py --demo
```

Choose **Record decision** beside the recommendation. Review the prefilled
plan, save it and use **Add review** to try recording a result. The local
demo uses a temporary project. Ctrl+C stops it and clears the entries.

For a read-only file, run `python scripts/build_report.py --demo --strict --open`
or download [sample-report.html](examples/sample-report.html) using **Download raw file**.
Copying a task never runs it.

### Why the example changed our minds

[Spec Kit issue #3478](https://github.com/github/spec-kit/issues/3478) asks for
space to think before writing a spec. On its own that sounds like a feature to
build. The [project's own guide](https://github.com/github/spec-kit/blob/425e9b14305d3e19547f36b9371c849c96fe6a74/README.md#idea-assessment)
already describes an assessment workflow and a handoff to specification.

So we looked at AlphaDiff v0.3. Readers had to scroll through four sections and
tick a box to copy a plan. The demo proposes a smaller bet. Put the task next
to the recommendation and see whether two of three builders can hand it to an
agent within a minute. **That's the proposed test.** We haven't measured that
outcome yet.

## Use it in your project

Install in an Agent Skills directory recognized by your coding agent. Pick one location.

```sh
# Inside your project for clients that read .agents/skills
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git .agents/skills/alphadiff

# Or install for your user in Claude Code
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git ~/.claude/skills/alphadiff

# Or install for your user in Cursor
git clone --branch refine/first-brief https://github.com/RuiChiZ/alphadiff.git ~/.cursor/skills/alphadiff
```

For clients that only import the default branch, use the extracted ZIP as a local skill if supported. Start a session in the project you want to improve.

**For a broken workflow**, try this prompt.

> Use AlphaDiff. Follow our quickstart in a clean directory, from cloning to
> the first useful result. Fix every blocker you can reproduce in that path.
> Show the file, line, and before and after checks. Stay offline after cloning.

Local repairs require no watchlist. The agent reproduces the failure. The
builder checks the cited source line. [See the real quickstart failure we found in AlphaDiff](docs/first-run.md).

**For an open product question**, try this instead.

> Use AlphaDiff. I have two hours to improve first-run onboarding. Read our code,
> compare one relevant GitHub or Gitee project and tell me what to try, what to
> skip and what result would make us stop. No new backend.

Next time, tell your agent **`alphadiff update`** and include any experiment
results. It checks the last successful snapshot and your dated decisions.
A popular issue can stay open for months. Seeing it again doesn't make it news.

| What happens | What you get |
| --- | --- |
| For a broken flow, the agent reproduces each failure and verifies the repair | [A local repair brief](docs/report.md#local-fixes) and before/after checks |
| The agent checks your repo and confirms scope before online research | `01_brief.md` with a user, a time budget and non-goals |
| Python samples GitHub or Gitee releases, commits, issues, comments, READMEs and dependencies | `.alphadiff/latest_signals.json` and a comparison with the previous scan |
| The agent connects evidence to code and chooses a test or a hold | `02_references.md`, `03_product_spec.md`, dated `diffs/` and `.alphadiff/report_data.json` |
| The builder checks citations and renders the brief | `alphadiff-report.html` with EN/中文, dark mode, print/PDF and task copy |

## Decision memory

Ask your agent to remember a choice in the current project.

> Record our decision to try manual sync first. Automatic uploads cost mobile data.
> We'll reconsider after two lost edits. Check in two weeks whether three testers
> can sync without help.

The journal keeps the original reason and expectations alongside later outcomes.
Use `alphadiff update` to revisit earlier decisions before chasing another feature.
From the AlphaDiff checkout, point `PROJECT` at your project. Open the
journal, check due reviews, or open a checked brief to record a task.

```sh
PROJECT=/path/to/your/project
python scripts/serve.py --project "$PROJECT" --memory
python scripts/memory.py --project "$PROJECT" list --due
# Once the agent has written .alphadiff/report_data.json
python scripts/serve.py --project "$PROJECT" --report
```

Decisions stay in `.alphadiff/decisions/` on this machine, outside shared
reports and Git. Reviews appear on demand. See [examples, privacy and backups](docs/decision-memory.md).

## Run the scripts directly

From the AlphaDiff checkout, point `PROJECT` at your project. Add a [watchlist](watchlist.yaml) there with the repositories you want to compare. The collector and renderer use the Python standard library. A coding agent or a human writes the recommendation.

```sh
PROJECT=/path/to/your/project
python scripts/fetch_signals.py --project "$PROJECT" --scan-local-only
# After reviewing the targets in "$PROJECT/watchlist.yaml"
python scripts/fetch_signals.py --project "$PROJECT"
python scripts/build_report.py --project "$PROJECT" --open
```

Without authored JSON the last command builds a descriptive snapshot. Use
`--strict` for an authored brief. It catches missing source URLs and altered
quotes against the saved excerpts. You still need to check the conclusions.
See [how matching and weekly comparisons work](docs/report.md).

**For work projects** keep `.alphadiff/` private and inspect the HTML before
sharing it. The local scan stays offline. Collection contacts the configured
forges. Public repositories can work without tokens. Hacker News search is
opt-in via `--hn` and sends target names to Algolia. Your agent's own data
settings still apply.

[Agent instructions](SKILL.md) · [Contributing](CONTRIBUTING.md) · [Apache-2.0](LICENSE)
