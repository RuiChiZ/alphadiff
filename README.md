# AlphaDiff v0.5

English · [简体中文](README.zh-CN.md)

**Find a product idea you would never have looked for.** AlphaDiff is a product research skill for coding agents. It studies your users' next decision, scouts alternatives and borrows interactions from other industries. Each issue lets you try a proposed experience, inspect the source material and choose a small experiment.

[Open the sample issue in Chinese](examples/product-inspiration.html) · [Product brief](examples/product.json) · [Ideas and citations](examples/ideas.zh.json)

Download the HTML and open it in a modern browser. In this issue, AlphaDiff studies itself. A reader has rejected the same daily reminder three times. Borrowing from music discovery and RSS readers, the demo explores how “I dislike reminders”, “already built” and “too busy” could steer the next search. This proposed interaction only changes the current page.

## In your workspace

Place this checkout in your agent's skills directory, for example `~/.agents/skills/alphadiff`. From the project you're building, ask the agent to run the skill.

> Use AlphaDiff to find a reason for someone to return after their first successful session. Pick the competitors yourself, then look at unrelated industries. Show me your strongest bet, an interactive example and the cheapest way to test it.

The [skill](SKILL.md) guides the agent through understanding the product, choosing public search terms, reading sources and writing an issue. No watchlist is required. Each issue opens with one priority. Up to four concepts include a cross-industry reference, why the idea fits here, a working illustration, a test and a limit to the analogy.

For a fresh issue, ask the agent to explore different industries and skip old suggestions. Keep `.alphadiff/discovery/` across runs for continuity. Discovery runs on invocation, with no background service.

## Run and verify

Use Python 3.10+ and its standard library. Run these commands from this checkout. For another product, change `--project` and use its own `.alphadiff/product.json`. The script tries known categories from the README when the brief is absent. For unfamiliar products, the agent can supply 1–3 generic search terms in the [brief](examples/product.json).

```sh
python3 scripts/discover.py --project . --brief examples/product.json --breadth 2 --per-search 3
python3 scripts/build_report.py --project . --mode discover --lang en --out alphadiff-report.leads.html
```

The result so far is a set of research leads. **Your agent or a human researcher writes the concepts.** Read the snapshot path printed by discovery and draft `.alphadiff/ideas.json` for this project. Use the current `run_id` and passages from this run. The [sample draft](examples/ideas.zh.json) is tied to its original search.

```sh
python3 scripts/build_report.py --project . --lang en --ideas .alphadiff/ideas.json
python3 scripts/build_report.py --project . --mode discover --lang en --theme auto --out alphadiff-report.auto.html
python3 -m unittest discover -s tests -v
```

- Open `alphadiff-report.html` in the project directory. Try each option and expand the excerpts. Printing shows all outcomes. The default palette uses Optiver-inspired blue and white. `--theme auto` detects an accent from a manifest, HTML, CSS or SVG, falling back to blue and white.
- `--breadth` selects 2–6 other fields, default 4. Set some or all with `analogies`. The job guides the remaining choices. `--per-search` selects 1–3 documents per query, default 2. Each search rechecks the leading available match and prefers unread products for the remaining slots. `--expand` rotates automatic fields and prefers unread products for every slot.
- Automatic discovery searches public GitHub repositories, sampling up to 12 results by stars per query. It filters archived projects, forks and common list repositories, then reads up to 60,000 characters per selected README. This favors popular open-source products. Access can be anonymous or use `GITHUB_TOKEN`, `GH_TOKEN` or gh login. An agent can add excerpts from product websites and help pages it has actually read via `--pages`. These are labeled separately.
- The local brief guides the search. Built-in searches, `public_queries`, `analogies[].query` and selected public repository names go to GitHub. Inspect query fields for sensitive terms. Ignore `.alphadiff/` in your target project's version control. Review the report for sensitive information before sharing it.
- Snapshots and checked stories live in `.alphadiff/discovery/runs/` and `stories/`. Use `--run RUN_ID` to rebuild offline. The validator checks quotations, source roles, distinct choices and stable idea IDs. Reusing an ID requires a new passage. Meaning, demand and novelty require judgment. Discovery exits 1 for warnings or no usable material. Inspect coverage before drawing conclusions.
- The [v0.4 workflow](docs/decision-review.md) still handles engineering decisions and observations from GitHub, Gitee and Hacker News. Use `--mode review` to select it. Without a mode or draft, the builder selects the newest collection. Use `--legacy` for v0.3 data.

[Apache License 2.0](LICENSE)
