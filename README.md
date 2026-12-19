# AlphaDiff v0.6

English · [简体中文](README.zh-CN.md)

**Discover a product choice you might have missed.** This skill for coding agents studies a user moment in your project, researches commercial products, looks for a similar problem in another industry and delivers an illustrated issue you can read offline.

[Download the sample issue](examples/field-notes.html) · [Source plan](examples/research-plan.json) · [Editorial draft](examples/issue.json)

Open the sample HTML in a modern browser. The fictional diary app shows two possible starting dates for a garden project. A forgotten mention in an old entry moves the beginning back two months.

## Run it in your project

Place the checkout in your agent's skills directory, for example `~/.agents/skills/alphadiff`. Once the agent can read [SKILL.md](SKILL.md), just ask from the workspace.

> Run AlphaDiff on this project.

Your agent chooses a question, searches public materials, checks the references and writes the issue. No watchlist required. Give the agent web search and local workspace access for the full workflow. The Python 3.10+ helpers use the standard library and need no additional model key.

## Where to start

- **Lead** answers one question immediately. Switch perspectives in the illustration to see the difference.
- **Products** lets you pick a question, inspect a screenshot or worked example, verify individual claims and visit the publisher.
- **Compare** connects the examples and shows how far the comparison holds.
- **Takeaway** offers one idea for your product, with a small test.

Interactive scenarios use fictional data. Official images, published examples and editorial interpretation have separate labels. The HTML embeds its assets. Print shows every choice. The default theme uses blue and white. Pass `--theme auto` to pick up the project's accent with a blue fallback.

## How it works

The agent searches for official help, product pages, release notes, examples and limitations. The collector anonymously reads a reviewed shortlist of public HTTPS URLs, ranks related on-site links using local terms and can embed publisher PNGs. It supports HTML, Markdown, JSON and PyPI publisher descriptions. For pages requiring a browser, independently verified excerpts are labeled separately. Product selection is open-ended. A published issue needs a documented commercial peer and a cross-industry product.

Run these commands from the skill directory with `PROJECT` set to the target workspace. The agent handles these steps in normal use.

```sh
python3 scripts/research.py --project "$PROJECT"
python3 scripts/research.py --project "$PROJECT" --read product-id/source-id
python3 scripts/build_report.py --project "$PROJECT" --lang en --issue "$PROJECT/.alphadiff/issue.json"
python3 scripts/build_report.py --project "$PROJECT" --mode research --lang en --run RUN_ID
python3 -m unittest discover -s tests
```

- Collection uses `.alphadiff/research-plan.json` in the target. The offline example includes supplied passages. Omit `excerpt` for a live request. Exit 1 means some material could not be retrieved. Inspect the snapshot before publishing.
- A researcher writes `.alphadiff/issue.json` against the current run. Validation checks product attribution, quotation matches, cross-product comparisons and repeats. Assessing the meaning and reliability of the claims remains the researcher's job.
- Open `alphadiff-report.html` in the target project. Keep `.alphadiff/research/runs/` and `issues/` locally for history and offline replay. Discovery runs on invocation. Review URLs and public search terms before use. Exclude research files from version control and check the final issue for sensitive information.
- Existing [v0.5 ideas](docs/inspiration.md), [v0.4 reviews](docs/decision-review.md) and `--legacy` reports remain available. Without a mode or draft the builder selects the latest collection and never silently reuses a previous issue.

[Apache License 2.0](LICENSE)
