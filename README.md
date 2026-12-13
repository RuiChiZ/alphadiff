# AlphaDiff

**Turn competitor updates into one experiment worth your time, or a reason to wait.**

[简体中文](README.zh-CN.md) · [Try the demo](#try-it-offline) · [Install the skill](#use-it-in-your-project) · [Report format](docs/report.md) · [Contribute](CONTRIBUTING.md)

You have a Saturday free. A competitor just shipped a feature and three people
asked about it. Should you follow? AlphaDiff helps your coding agent check the
request against **your code**, pick a small test and decide when to stop.

[![An AlphaDiff brief recommending a two-hour handoff experiment and deferring two features](assets/brief.png)](examples/sample-report.html)

## Try it offline

With Python 3.10+ and Git, run the following in a terminal. The demo needs no agent, API key, package install or server.

```sh
git clone https://github.com/RuiChiZ/alphadiff.git
cd alphadiff
python scripts/build_report.py --demo --strict --open
```

You can also download [sample-report.html](examples/sample-report.html) and open it in a browser. GitHub shows the source by default. Use **Download raw file**. Switch languages, expand **Skip for now**, or choose **Copy experiment** to see the proposed task. Copying never runs it.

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
git clone https://github.com/RuiChiZ/alphadiff.git .agents/skills/alphadiff

# Or install for your user in Claude Code
git clone https://github.com/RuiChiZ/alphadiff.git ~/.claude/skills/alphadiff

# Or install for your user in Cursor
git clone https://github.com/RuiChiZ/alphadiff.git ~/.cursor/skills/alphadiff
```

For WorkBuddy, import `https://github.com/RuiChiZ/alphadiff` from **Skills → Import from GitHub**. Start a session in the project you want to improve and try this prompt.

> Use AlphaDiff. I have two hours to improve first-run onboarding. Read our code,
> compare one relevant GitHub or Gitee project and tell me what to try, what to
> skip and what result would make us stop. No new backend.

Next time, tell your agent **`alphadiff update`** and include any experiment
results. It checks the last successful snapshot and your dated decisions.
A popular issue can stay open for months. Seeing it again doesn't make it news.

| What happens | What you get |
| --- | --- |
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
Open the local journal or check reviews due today.

```sh
python scripts/serve.py --project . --memory
python scripts/memory.py --project . list --due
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
