# alphadiff

**Git-native project discovery & competitor radar skill for AI coding agents.**

`alphadiff` turns your AI coding agent into a disciplined product researcher and continuous competitive intelligence radar—producing version-controlled, evidence-backed Markdown artifacts right inside your repository.

---

## Core Features

### 1. Gate-First Scoping
Before running a single search, `alphadiff` enforces a strict scoping gate: at most **4 high-leverage questions** to lock down Target Users, Core Scenarios, Positioning, and explicit **Non-Goals**. No research starts until you confirm and commit `01_brief.md`.

### 2. High-Signal OSS Hunting
Instead of summarizing landing pages and marketing fluff, `alphadiff` hunts verifiable engineering signals:
- **Last 90 days of commit velocity & architectural changes**
- **Dependency shifts** (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, etc.)
- **Upvoted Open Issues & PRs** revealing unmet user pain and roadmap pressure
- **Hacker News (HN) discussions** for unfiltered developer sentiment

Every insight is captured in `02_references.md`, registered in `watchlist.yaml`, and synthesized into `03_product_spec.md` with three mandatory buckets—**Must-Have**, **Differentiators**, and **Anti-Patterns**—each backed by verifiable source links.

### 3. Git-Style Semantic Diffs
Run `alphadiff update` on a regular cadence. The skill reads `01_brief.md` and `watchlist.yaml`, fetches **only incremental changes since `last_checked`**, filters out formatting/chore noise, and writes a clean `diffs/diff_YYYYMMDD.md` report tagging every meaningful shift with an actionable verdict: **`Copy`**, **`Counter`**, or **`Ignore`**.

---

## Repository Layout

```text
alphadiff/
├── README.md
├── SKILL.md
├── watchlist.yaml
└── templates/
    ├── 01_brief.md
    ├── 02_references.md
    ├── 03_product_spec.md
    └── diff_report.md
```

---

## Quick Start & Agent Integration

### WorkBuddy
1. Open **WorkBuddy** → **Skills** → **Import from GitHub**.
2. Paste this repository URL (`https://github.com/ZyxxyzLeo/alphadiff`) and confirm import.
3. Start a chat and invoke:
   - **0-to-1 discovery**: *"Use alphadiff to scope and research my new project: `<idea>`"*
   - **Periodic diff**: *"alphadiff update"*

### Claude Code
Install as a project skill or user-level skill:

```bash
# User-level (available across all projects)
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.claude/skills/alphadiff

# Or project-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git .claude/skills/alphadiff
```

Then prompt Claude Code with `/alphadiff` or *"Use alphadiff to start 0-to-1 discovery..."* / *"Run alphadiff update"*.

### Cursor
Add the skill to your workspace or global skills directory:

```bash
# Project-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git .cursor/skills/alphadiff

# Or user-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.cursor/skills/alphadiff
```

In Cursor Agent mode, reference `@SKILL.md` (or ask directly to run `alphadiff` / `alphadiff update`).

---

## Workflow at a Glance

| Mode | Trigger | Inputs | Outputs |
| :--- | :--- | :--- | :--- |
| **Mode A: 0-to-1 Discovery** | New project idea / `"use alphadiff"` | User answers (max 4 questions) | `01_brief.md`, `02_references.md`, `watchlist.yaml`, `03_product_spec.md` |
| **Mode B: Periodic Diff** | `"alphadiff update"` | `01_brief.md`, `watchlist.yaml` | `diffs/diff_YYYYMMDD.md`, updated `watchlist.yaml` (`last_checked`) |

---

## License

Licensed under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
