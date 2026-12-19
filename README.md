# alphadiff v0.4

English · [简体中文](README.zh-CN.md)

**What should we build next? Which assumption has stopped holding up?** This coding-agent skill compares changes in related open-source projects with the code you maintain. A review can keep, revise, drop or investigate a decision. Unchanged evidence produces no repeat recommendations.

[First run](examples/sample-report.html) · [Repeat run](examples/repeat-report.html) · [Agent review input](examples/review.zh.json)

Download the standalone HTML to read or print it. In this Chinese-language example, alphadiff reviewed its own product against Spec Kit and repo-intel. Two GitHub sources provided 44 baseline observations. The agent dropped one assumption and revised another. The second run saw the same 44 observations and issued no recommendations.

## Verify the report theme

Download [the first report](examples/sample-report.html) and open it in a modern browser. The default is Optiver-inspired blue and white. Toggle **Match project** (跟随仓库) in the header for the dark version. The alphadiff banner supplies mint green `#34d399`. Print stays light.

After a fetch, render both versions offline:

```sh
python3 scripts/build_report.py --project . --out alphadiff-report.blue.html
python3 scripts/build_report.py --project . --theme auto --out alphadiff-report.auto.html
```

Auto checks common paths inside `--project` for web manifest `theme_color`, HTML `theme-color`, CSS brand variables, then SVG logos and banners. It recognizes hex colors and comma-separated integer RGB values and ignores near-neutrals. Dark accents are lightened for text contrast. If no accent is found, the CLI prints `fallback to optiver` and the report omits the switch. Bitmap-only branding, dynamic styles and unusual paths may trigger fallback. Run `python3 -m unittest tests.test_theme -v` for offline verification.

## With a coding agent

Place the checkout in your agent's skills directory, for example `~/.agents/skills/alphadiff`. From your project, ask:

> Use alphadiff to check whether we should build offline mode. We thought every alternative required a network connection. Look for evidence against that belief, inspect our startup code, and give me one small experiment with acceptance checks.

Ask for **alphadiff update** next time. [SKILL.md](SKILL.md) describes the workflow. An existing project can start with a single question.

## On the command line

Python 3.10+ with the standard library. No server or separate LLM key required. Run from this checkout for a demo. To analyze a different project, point `--project` at its root and place a `watchlist.yaml` there.

```yaml
project:
  name: "my-tool"
targets:
  - name: "Spec Kit"
    platform: "github"
    repo: "github/spec-kit"
    issues: "3478,4156"
```

```sh
python3 scripts/fetch_signals.py --project . --scan-local-only
python3 scripts/fetch_signals.py --project . --no-hn
python3 scripts/build_report.py --project . --lang en
```

The first observation establishes a baseline. The CLI alone generates an evidence log. **A human or agent supplies the judgment.** Before the next fetch, write a review following [the example](examples/review.zh.json) and [validation rules](SKILL.md). Use your current run ID, exact quotations and local source anchors.

```sh
python3 scripts/build_report.py --project . --review .alphadiff/draft.json
# On the next run, advance dates for successful sources
python3 scripts/fetch_signals.py --project . --no-hn --update-cursor
python3 scripts/build_report.py --project .
python3 -m unittest discover -s tests -v
```

## How to read a result

- Open `alphadiff-report.html`. The local `.alphadiff/runs/` directory stores snapshots and `reviews/` stores checked decisions. Use `--run <run_id>` to rebuild a past report against current code anchors. Keep this state across machines if you need continuity. Review artifacts for private information before sharing.
- Every decision must cite a baseline, new or changed observation. The validator checks exact passages in successful sources, distinct counterevidence, confidence, unique lines in local files and nonempty acceptance checks. Only a low-confidence investigation may substitute a documented search gap for counterevidence. The script cannot establish causality or demand. A change to a previously cited item triggers a `recheck` entry.
- Exit 1 indicates failed sources. Inspect `status` and `last_success`. Failure retains the last successful index and cursor. HN skipped and zero matches are distinct. Upgrading from v0.3 starts a new baseline. Use `build_report.py --legacy` for old report data.
- `--since YYYY-MM-DD` selects a start for commits and HN, defaulting to 90 days ago. A normal scan samples 25 commits. With `--update-cursor`, the collector pages commits and stops with a source failure at the ten-page limit. The flag rewrites the supported watchlist schema. Dates overlap at UTC midnight and stable IDs remove repeats.
- Coverage includes README, root manifests, the latest 12 release entries, eight popular or recently updated open issues, up to 24 tracked issue numbers and explicit pins. Discussion samples include up to five comments from the final page. Gitee also samples open PRs. First seen does not imply newly shipped. Leaving the ranking does not imply closure. HN returns metadata for up to four stories above 15 points, with no comment text.
- Public APIs can work anonymously. GitHub uses `GITHUB_TOKEN`, `GH_TOKEN` or gh login. Gitee uses `GITEE_TOKEN`. Allow the relevant hosts `api.github.com`, `gitee.com` and optionally `hn.algolia.com`. Check which names may be sent to public services before querying private projects.

[Apache License 2.0](LICENSE)
