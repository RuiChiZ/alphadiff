<div align="center">

![alphadiff — Git-native project discovery & competitor intelligence skill for AI coding agents](assets/banner.svg)

# alphadiff

**PM-grade project discovery & Deep Repo X-Ray skill for AI coding agents — GitHub + Gitee dual-forge, zero-fluff evidence, and an editorial single-file HTML brief.**

*Markdown is for Git. Product reviews deserve an editorial brief a PM will actually read.*

<p>
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-34D399?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-SKILL.md-38BDF8?style=for-the-badge" alt="Agent Skill Spec"></a>
  <img src="https://img.shields.io/badge/Forges-GitHub_%2B_Gitee-F43F5E?style=for-the-badge" alt="GitHub and Gitee Support">
  <img src="https://img.shields.io/badge/Output-Editorial_HTML_Brief_(EN%2F中文)-A78BFA?style=for-the-badge" alt="Editorial HTML Report">
  <img src="https://img.shields.io/badge/Dependencies-Zero_(Python_Stdlib)-64748B?style=for-the-badge" alt="Zero Dependencies">
</p>

<p>
  <a href="#why-alphadiff-v03">Why alphadiff</a> ·
  <a href="#editorial-html-brief-zero-server">Editorial Brief</a> ·
  <a href="#deep-repo-x-ray-github--gitee">Deep X-Ray (GitHub + Gitee)</a> ·
  <a href="#how-it-works">Workflow</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

</div>

---

## Why `alphadiff` v0.3?

Most AI competitor research fails two tests: **the insights read like generic fluff**, and **the output is an unreadable Markdown wall (or a clunky dev dashboard) that no PM will ever open**.

| Typical AI Research Prompt | `alphadiff` v0.3 |
| :--- | :--- |
| Analyzes competitors in a vacuum with zero knowledge of your codebase | **Local-First Context Scan** — scans your own repo (`README`, tree, manifests) first so every gap is anchored to what you *actually* built |
| Only skims landing pages or 1-line commit titles | **Deep Repo X-Ray (GitHub + Gitee)** — extracts competitor **READMEs, top-level trees, actual dependency manifests, full Open Issue bodies & top comments, Release notes, and HN threads** |
| Writes vague corporate platitudes (*"improve UX / optimize performance"*) | **Anti-Fluff Contract** — forces concrete capability comparisons, verbatim **Voice of Customer** pain quotes, and `Copy / Counter / Avoid` cards with Priority (`P0–P2`) & Effort (`S/M/L`) |
| Dumps 800 lines of Markdown or requires starting a local server just to read | **Editorial Single-File HTML Brief (`alphadiff-report.html`)** — warm-paper light mode (+ Dark toggle), **EN / 中文** switcher, clean citation chips, interactive sprint checkboxes, and **1-click Print / PDF** |

---

## Editorial HTML Brief (Zero Server)

When `alphadiff` finishes a 0-to-1 discovery or weekly `alphadiff update`, it compiles a single, shareable **`alphadiff-report.html`** and opens it directly — no local server, no `npm install`, no buried tabs:

1. **01 · 30-Second Executive Verdict** — One bold bottom-line judgment + 3 callouts (**Biggest Opportunity**, **Biggest Threat**, **Top Trap to Avoid**).
2. **02 · Head-to-Head Capability Matrix** — Your repo (`Ours`) side-by-side against GitHub & Gitee competitors (`Leading` / `Parity` / `Partial` / `Missing` / `User Pain`), with a 1-click **"Gaps & Pain Only"** filter.
3. **03 · Voice of Customer Wall** — Real verbatim pain quotes from GitHub/Gitee Issues & HN comments (with 👍 counts, clean `Issue #142 ↗` chips, and *"Implication for us"* takeaways).
4. **04 · Architecture & Tech Stack X-Ray** — Actual dependency chips parsed from `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `pom.xml` + recent 90-day engineering bets and trade-offs.
5. **05 · Actionable Sprint Queue (`Copy` · `Counter` · `Avoid`)** — Check the items you approve for next sprint and hit **📋 Copy Sprint Brief for Agent** to hand straight back to WorkBuddy / Claude Code / Cursor.
6. **Ready to Share** — Built-in **EN / 中文** switcher, **☀️ / 🌙** theme toggle, and `@media print` styling (`🖨 PDF`) for instant team sharing.

---

## Deep Repo X-Ray (GitHub + Gitee)

`scripts/fetch_signals.py` runs on **Python 3 standard library only** and treats **GitHub REST API v3** and **Gitee OpenAPI v5** as equal first-class citizens:

```yaml
targets:
  - name: "global-benchmark"
    platform: "github"                      # GitHub REST API v3
    repo: "org-a/competitor-a"
    url: "https://github.com/org-a/competitor-a"
    last_checked: "2026-11-15"

  - name: "domestic-benchmark"
    platform: "gitee"                       # Gitee OpenAPI v5
    repo: "org-b/competitor-b"
    url: "https://gitee.com/org-b/competitor-b"
    last_checked: "2026-11-15"
```

- **Auto-detection**: URLs containing `gitee.com` route automatically to `https://gitee.com/api/v5`.
- **Optional Auth** (public repos work out of the box; set env vars for private repos or higher limits):
  ```bash
  export GITHUB_TOKEN="ghp_..."   # Auto-falls back to `gh auth token` if installed
  export GITEE_TOKEN="..."        # Gitee personal access token (API v5)
  ```

---

## How It Works

```mermaid
flowchart LR
    subgraph P1["Phase 1 · Context-Aware Gate (Offline)"]
        L["Scan Our Repo First\n(--scan-local-only)"] --> G["≤ 4 Strategic Questions\nLock 01_brief.md"]
    end

    subgraph P2["Phase 2 · Deep Repo X-Ray"]
        X["scripts/fetch_signals.py\nGitHub API + Gitee API v5 + HN"] --> E["README · Tree · Real Deps\nIssue Bodies & Comments · Releases"]
    end

    subgraph P3["Phase 3 · Anti-Fluff Synthesis & Delivery"]
        S["Markdown Ledger in Git\n02_references · 03_product_spec · diffs/"] --> R["scripts/build_report.py --open\nalphadiff-report.html (Zero Server)"]
    end

    G --> X
    E --> S
```

---

## Quick Start

### 1. Install into Your AI Coding Agent

#### WorkBuddy
1. Open **WorkBuddy** → **Skills** → **Import from GitHub** (or your Gitee mirror).
2. Paste `https://github.com/RuiChiZ/alphadiff` and confirm import.

#### Claude Code / Cursor / Antigravity
```bash
# Claude Code
git clone https://github.com/RuiChiZ/alphadiff.git ~/.claude/skills/alphadiff

# Cursor
git clone https://github.com/RuiChiZ/alphadiff.git ~/.cursor/skills/alphadiff

# Antigravity / generic Agent Skills directory
git clone https://github.com/RuiChiZ/alphadiff.git .agents/skills/alphadiff
```

### 2. Trigger Inside Your Project (e.g., `flagship/`)

```text
# Mode A — 0-to-1 discovery & head-to-head brief
Use alphadiff skill to scope flagship and build a deep competitor intelligence brief.

# Mode B — Weekly incremental semantic diff
alphadiff update
```

### 3. Run Scripts Directly (Optional CLI)

```bash
# Scan your local repo offline
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship --scan-local-only

# Run Deep Repo X-Ray across GitHub + Gitee targets in watchlist.yaml
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship

# Compile & auto-open the single-file editorial HTML brief
python /path/to/alphadiff/scripts/build_report.py --project ./flagship --open
```

---

## Repository Structure

```text
alphadiff/
├── assets/
│   └── banner.svg             # Vector hero banner
├── scripts/
│   ├── fetch_signals.py       # Deep Repo X-Ray (Local scan + GitHub REST + Gitee API v5 + HN)
│   ├── build_report.py        # Compiles & opens single-file editorial `alphadiff-report.html`
│   ├── state_parser.py        # Zero-dep Markdown / YAML / JSON state parser
│   ├── build_ui.py            # Optional static workbench builder
│   └── serve.py               # Optional localhost auto-write workbench server
├── templates/
│   ├── report_app.html        # Publication-grade editorial HTML report (Light/Dark + EN/中文 + PDF)
│   ├── ui_app.html            # Optional interactive workbench template
│   ├── 01_brief.md            # Gate-locked project brief template
│   ├── 02_references.md       # Deep reference log template
│   ├── 03_product_spec.md     # Must-Have / Differentiators / Anti-Patterns spec template
│   └── diff_report.md         # Incremental semantic diff template
├── SKILL.md                   # Anti-Fluff Contract & agent workflow
├── watchlist.yaml             # Dual-forge example manifest (GitHub + Gitee)
├── LICENSE                    # Apache-2.0
├── README.md
└── README.zh-CN.md
```

---

## Roadmap

- [x] Context-Aware Phase 1 Gate & Incremental `alphadiff update`
- [x] **Deep Repo X-Ray** across **GitHub + Gitee** (README, tree, real deps, issue bodies/comments, releases, HN)
- [x] **Anti-Fluff Contract** + **Editorial Single-File HTML Brief** (Warm-light default, Dark toggle, EN/中文 switcher, PDF export, Sprint Brief copy)
- [ ] GitLab & self-hosted Gitea adapter
- [ ] GitHub Actions & Gitee Go cron workflow for automated weekly brief PRs

---

## License

Released under the [Apache License 2.0](LICENSE).
