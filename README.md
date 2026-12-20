# AlphaDiff v0.8

English · [简体中文](README.zh-CN.md)

**Which choices in open-source products are worth borrowing?** AlphaDiff is a skill for coding agents. Your agent maps the current product, looks for peers and adjacent tools on GitHub, reads their documentation and implementation, then proposes experiments grounded in what it found.

Place this checkout in your agent's skills directory, for example `~/.agents/skills/alphadiff`. Once the agent can read [SKILL.md](SKILL.md), ask from the target workspace.

> Run AlphaDiff on this project.

The agent interprets the product, investigates sources and writes the brief. Give it local file access and public internet access. The helpers use Python 3.10+ and the standard library. They need no extra model key.

## Read the brief

Open `alphadiff-report.html` in the target. Pick a question from the opening directory to see the relevant project, its limitations and expandable quotations. GitHub links point to pinned revisions. Jump to Ideas to see a proposed change, an inexpensive test and when to stop.

Scope shows the users, tasks, evidence and unknowns. The report distinguishes a supplied Markdown overview or partial context from direct repository inspection. The HTML works offline and prints every demo choice. The default theme is blue and white. Use `--theme auto` to follow a detected brand color with a blue fallback.

## Research boundaries

- Start from current navigation, documentation and real workflows. Map the product before selecting a feature. Open-source peers come first. Commercial documentation and distant comparisons are optional.
- Use generic public search terms. GitHub cases need both documentation and code. Scripts check quotation matches. The agent checks meaning. Source inspection cannot establish user outcomes.
- Exclude past debugging, issue trackers and troubleshooting chats. Prior reports feed a local repeat check only at publication. The check can miss paraphrases. Host memory remains under the host's control.
- Review queries for sensitive information. Keep private files, scratch directories, reports and `.alphadiff/` out of version control.

[Commands and schema](docs/strategy.md) · [v0.7 standalone issues](docs/fieldwork-v07.md) · [v0.6 issues](docs/field-notes.md) · [v0.5 ideas](docs/inspiration.md) · [v0.4 reviews](docs/decision-review.md)

Run `python3 -m unittest discover -s tests` for offline verification.

[Apache License 2.0](LICENSE)
