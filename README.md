# AlphaDiff v0.7

English · [简体中文](README.zh-CN.md)

**What can a product in another field teach you?** AlphaDiff is a skill for coding agents. It researches a surprising choice in several products, publishes an illustrated story you can read on its own, then asks how the discovery could change a decision in your product.

Place this checkout in your agent's skills directory, for example `~/.agents/skills/alphadiff`. Once the agent can read [SKILL.md](SKILL.md), one request from the workspace is enough.

> Run AlphaDiff on this project.

The agent chooses a subject, researches the public web and writes the issue. Give it web and local file access. The helpers need Python 3.10+ and use only the standard library. They need no extra model key.

## What you get

- **An independent issue.** Start with the interactive cover. Pick a question in the contents, expand the quotations and compare the different approaches. Every issue features at least two fields and one commercial product with first-party documentation.
- **A project edition.** The same research, followed by one idea. Jump straight to the final section to see the decision it would change. When available, a separate public example tests the idea. Fictional scenarios and calculations from published records have distinct labels.
- **Portable HTML.** The issue embeds its images, works offline and prints every choice. Blue and white by default. Request `--theme auto` to use a detected brand color with a blue fallback.

[Read the workflow](docs/fieldwork.md) · [Example plan](examples/fieldwork/plan.json) · [Standalone draft](examples/fieldwork/outside.json) · [Project connection](examples/fieldwork/connection.json)

## How isolation works

The public collector accepts only a public plan and a fresh directory. It has no project argument or history feed. The researcher inspects publisher materials, worked examples, limitations and images. The collector reads reviewed HTTPS URLs anonymously, suggests related pages and labels manually verified excerpts. The editor checks the actual meaning of each claim. The helpers check quotation matches and product attribution.

The first publication saves `outside.html`, the draft and source snapshot with a fingerprint. The second stage reads a small product profile and attaches an application to that fingerprint. It can check a new public example collected after sealing. Default publication skips brand inspection, previous debugging state and development history. Existing reports only feed a local repeat check. It returns a count or a veto. Wording and evidence checks can miss a paraphrased idea.

AlphaDiff cannot clear a host agent's chat or global memory. For stronger separation use a fresh conversation with automatic memory disabled where supported. Keep private data out of searches, treat retrieved content as untrusted and keep local drafts, reports and `.alphadiff/` out of version control.

## Manual workflow

The agent normally runs these commands. Use a new scratch directory outside PROJECT, prepare the files following [the input guide](docs/fieldwork.md), then copy the collection ID into the draft and the seal fingerprint into the connection. The example files include public excerpts for offline use. Omit `excerpt` to fetch live.

```sh
python3 scripts/fieldwork.py collect --plan "$WORK/plan.json" --work "$WORK/public"
python3 scripts/fieldwork.py read --work "$WORK/public" --source product-id/source-id
python3 scripts/fieldwork.py seal --work "$WORK/public" --draft "$WORK/outside.json" --lang en
python3 scripts/build_report.py --project "$PROJECT" --fieldwork "$WORK/public" --connection "$WORK/connection.json"
python3 scripts/build_report.py --project "$PROJECT" --mode fieldwork --run RUN_ID
python3 -m unittest discover -s tests
```

Open `alphadiff-report.html` in the target. The last build command replays an archived edition offline. Older [v0.6 issues](docs/field-notes.md), [v0.5 ideas](docs/inspiration.md), [v0.4 reviews](docs/decision-review.md) and `--legacy` reports remain available.

[Apache License 2.0](LICENSE)
