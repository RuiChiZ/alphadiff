<div align="center">

![alphadiff — Git-native project discovery & competitor radar skill for AI coding agents](assets/banner.svg)

# alphadiff

**Git-native project discovery & competitor radar skill for AI coding agents — with a Dual-Mode Interactive Workbench and native GitHub + Gitee support.**

*Markdown is for Git. Real product decisions deserve an interactive workbench.*

<p>
  <strong>English</strong> · <a href="README.zh-CN.md">简体中文</a>
</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-34D399?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-SKILL.md-38BDF8?style=for-the-badge" alt="Agent Skill Spec"></a>
  <img src="https://img.shields.io/badge/Forges-GitHub_%2B_Gitee-F43F5E?style=for-the-badge" alt="GitHub and Gitee Support">
  <img src="https://img.shields.io/badge/UI-Dual--Mode_Workbench_(EN%2F中文)-A78BFA?style=for-the-badge" alt="Dual-Mode Interactive UI">
  <img src="https://img.shields.io/badge/Dependencies-Zero_(Python_Stdlib)-64748B?style=for-the-badge" alt="Zero Dependencies">
</p>

<p>
  <a href="#why-alphadiff">Why alphadiff</a> ·
  <a href="#interactive-workbench-dual-mode">Interactive Workbench</a> ·
  <a href="#github--gitee-dual-forge-engine">GitHub + Gitee Engine</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

</div>

---

## Why `alphadiff`?

Reading 800-line AI-generated Markdown walls to make product decisions is broken. Letting agents blindly Google SEO blogs before locking your scope is even worse.

| Typical AI Research Prompt | `alphadiff` v0.2 |
| :--- | :--- |
| Dumps walls of unreadable Markdown in chat | **Dual-Mode Interactive Workbench** — visual Scoping Gate form, 3-column Spec Kanban, GitHub/Gitee Radar Matrix, and 1-click **`Copy` / `Counter` / `Ignore`** triage |
| Only understands GitHub (or guesses from stale web search) | **Native GitHub + Gitee Dual-Forge Collector** — deterministic Python stdlib script queries **GitHub REST API** & **Gitee OpenAPI v5** directly for commits, dependency manifest diffs, open issues, PRs, releases, and HN threads |
| Googles landing pages before understanding your constraints | **Gate-First Scoping** — ≤ 4 high-leverage questions; **zero search** until `01_brief.md` is locked |
| Unverified wishlists with hallucinated links | **Evidence-Locked Spec** — every item forced into **`Must-Have`**, **`Differentiators`**, or **`Anti-Patterns`** with clickable citations |
| Stale the day after creation | **Git-Style Semantic Diffs** — `alphadiff update` scans strictly after `last_checked`, filters lint/chore noise, and writes `diffs/diff_YYYYMMDD.md` |

---

## Interactive Workbench (Dual-Mode)

`alphadiff` keeps Markdown & YAML as the **Git-native source of truth**, while giving humans a fast, zero-dependency visual UI (`templates/ui_app.html`) that works in **two seamless modes**:

| Mode | How to Open | What You Can Do |
| :--- | :--- | :--- |
| **Live Auto-Write Mode** *(Recommended)* | `python scripts/serve.py --project ./flagship` (opens `http://127.0.0.1:4173`) | Edit & lock `01_brief.md` in a form · Add/remove **GitHub & Gitee** targets · Click **↻ Sync GitHub & Gitee** live · Click **`+ Copy` / `~ Counter` / `- Ignore`** to write straight to `diffs/diff_YYYYMMDD.md` & `03_product_spec.md` with zero copy-pasting |
| **Static Offline Mode** *(Zero Server)* | `python scripts/build_ui.py --project ./flagship` → open `alphadiff-ui.html` directly in browser or WorkBuddy preview | Full 4-tab interactive dashboard offline (search, forge filter, Spec Kanban, Diff timeline) · Click decisions locally and hit **📋 Copy Decisions for Agent** to send them back in 1 paste |

### 4 Purpose-Built Views
1. **`01 · Scoping Gate`** — Interactive Phase 1 brief editor & Gate Lock switch (`01_brief.md`).
2. **`02 · Radar & Live Triage`** — KPI strip, **GitHub** & **Gitee** target cards, signal type filters (`Release` / `Dep Shift` / `Issue` / `Commit` / `HN`), and 1-click `Copy / Counter / Ignore` triage buttons.
3. **`03 · Product Spec Board`** — 3-column Kanban board (**Must-Have** · **Differentiators** · **Anti-Patterns**) with live search, clickable evidence URLs, and quick-add form.
4. **`04 · Semantic Diffs`** — Versioned timeline switcher across `diffs/diff_YYYYMMDD.md` reports with verdict filters.

---

## GitHub + Gitee Dual-Forge Engine

Teams in China and global OSS projects often split across **Gitee** and **GitHub**. `scripts/fetch_signals.py` natively supports both with **zero third-party dependencies**:

```yaml
targets:
  - name: "global-benchmark"
    platform: "github"                      # Uses GitHub REST API v3
    repo: "org-a/competitor-a"
    url: "https://github.com/org-a/competitor-a"
    last_checked: "2026-11-15"

  - name: "domestic-benchmark"
    platform: "gitee"                       # Uses Gitee OpenAPI v5
    repo: "org-b/competitor-b"
    url: "https://gitee.com/org-b/competitor-b"
    last_checked: "2026-11-15"
```

- **Auto-detection**: Even if `platform` is omitted, URLs containing `gitee.com` route automatically to Gitee OpenAPI v5 (`https://gitee.com/api/v5`).
- **Real engineering signals collected per repo**:
  - Non-noise commits since `last_checked` (automatically filters `chore:`, `ci:`, `docs:`, `lint:`, merge commits, and patch bumps)
  - Dependency manifest shifts (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `requirements.txt`, `pom.xml`)
  - Top active/upvoted Open Issues & Pull Requests
  - Releases & changelogs since `last_checked`
  - Optional Hacker News discussions via Algolia API
- **Authentication (optional for public repos)**:
  ```bash
  # GitHub (automatically falls back to `gh auth token` if installed)
  export GITHUB_TOKEN="ghp_..."

  # Gitee (for private repos or higher API rate limits)
  export GITEE_TOKEN="your_gitee_personal_access_token"
  ```

---

## How It Works

```mermaid
flowchart LR
    subgraph A["Mode A · 0-to-1 Discovery"]
        direction TB
        P1["Phase 1: Hard Gate\nInteractive Form or ≤4 Qs\n(No Search Allowed)"] --> B["01_brief.md\n(Locked)"]
        B --> P2["Phase 2: Dual-Forge Hunt\nscripts/fetch_signals.py\nGitHub API + Gitee API v5 + HN"]
        P2 --> R["02_references.md\n+ watchlist.yaml"]
        R --> P3["Phase 3: Spec Synthesis\nMust-Have · Differentiators · Anti-Patterns"]
        P3 --> S["03_product_spec.md"]
    end

    subgraph UI["Dual-Mode Interactive Workbench"]
        direction TB
        LIVE["serve.py (localhost:4173)\nLive Sync & Auto-Write"]
        STAT["build_ui.py → alphadiff-ui.html\nOffline Preview & Copy Prompt"]
    end

    subgraph BMode["Mode B · alphadiff update"]
        direction TB
        U["Incremental Delta Fetch\nChanges > last_checked"] --> F["Noise Filter\nDrop chores / lint / merges"]
        F --> OUT["diffs/diff_YYYYMMDD.md\nCopy · Counter · Ignore"]
        OUT --> CUR["Advance last_checked\nin watchlist.yaml"]
    end

    S --> UI
    B -.-> U
    R -.-> U
    OUT --> UI
    LIVE -.->|"1-click Triage & Gate Lock"| S
```

---

## Quick Start

### 1. Install the Skill into Your Coding Agent

#### WorkBuddy
1. Open **WorkBuddy** → **Skills** → **Import from GitHub** (or your Gitee mirror URL).
2. Paste `https://github.com/ZyxxyzLeo/alphadiff` and confirm import.

#### Claude Code
```bash
# User-level (works in every project, e.g. flagship/)
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.claude/skills/alphadiff
```

#### Cursor / Antigravity / Other `SKILL.md` Agents
```bash
# Cursor
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.cursor/skills/alphadiff

# Antigravity / generic Agent Skills directory
git clone https://github.com/ZyxxyzLeo/alphadiff.git .agents/skills/alphadiff
```

### 2. Run Inside Your Project Directory (e.g. `flagship/`)

```bash
# Launch the Live Interactive Workbench for flagship/ (auto-opens browser)
python /path/to/alphadiff/scripts/serve.py --project ./flagship

# Or fetch GitHub + Gitee signals and compile a standalone offline HTML snapshot
python /path/to/alphadiff/scripts/fetch_signals.py --project ./flagship
python /path/to/alphadiff/scripts/build_ui.py --project ./flagship
```

Or simply prompt your agent inside `flagship/`:

```text
# Mode A — Start 0-to-1 discovery
Use alphadiff to scope flagship and launch the interactive workbench.

# Mode B — Weekly GitHub + Gitee competitor diff
alphadiff update
```

### Optional: Dual-Remote Sync (GitHub + Gitee)

Keep your own `alphadiff` fork or `flagship` project mirrored across both GitHub and Gitee:

```bash
git remote add gitee https://gitee.com/<your-username>/alphadiff.git
git push origin main
git push gitee main
```

---

## Repository Structure

```text
alphadiff/
├── assets/
│   └── banner.svg             # Vector hero banner (GitHub light & dark ready)
├── scripts/
│   ├── state_parser.py        # Zero-dep Markdown / YAML / JSON state engine
│   ├── fetch_signals.py       # Dual-Forge collector (GitHub REST + Gitee API v5 + HN)
│   ├── build_ui.py            # Compiles standalone offline `alphadiff-ui.html`
│   └── serve.py               # Localhost interactive workbench with live file writeback
├── templates/
│   ├── ui_app.html            # Dual-Mode Interactive Workbench UI
│   ├── 01_brief.md            # Phase 1 Gate brief template
│   ├── 02_references.md       # Phase 2 high-signal OSS research template
│   ├── 03_product_spec.md     # Phase 3 Must-Have / Differentiators / Anti-Patterns spec
│   └── diff_report.md         # Mode B incremental semantic diff template
├── SKILL.md                   # Agent skill instructions (Mode A, Mode B, Dual-Forge, UI)
├── watchlist.yaml             # Dual-forge example manifest (GitHub + Gitee)
├── LICENSE                    # Apache-2.0
└── README.md
```

---

## Roadmap

- [x] Gate-First 0-to-1 Discovery (`Mode A`) & Incremental Semantic Diff (`Mode B`)
- [x] **Dual-Forge Collector** (`GitHub REST API` + `Gitee OpenAPI v5` + HN Algolia) with zero dependencies
- [x] **Dual-Mode Interactive Workbench** (Live localhost writeback + Offline static HTML snapshot)
- [ ] GitLab / self-hosted Gitea forge adapter
- [ ] GitHub Actions & Gitee Go workflow templates for automated weekly diff PRs
- [ ] Curated community `watchlist.yaml` presets (AI Agents, DevTools, Local-First Apps)

---

## License

Released under the [Apache License 2.0](LICENSE).

<div align="center">
  <br />
  <sub>If <code>alphadiff</code> saves you from reading Markdown walls and building the wrong thing, consider dropping a ⭐ on the repo.</sub>
</div>
