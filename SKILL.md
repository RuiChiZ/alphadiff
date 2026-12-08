---
name: alphadiff
description: >-
  Git-native project discovery & competitor radar skill for AI coding agents
  with Dual-Forge support (GitHub + Gitee) and a Dual-Mode Interactive HTML
  Workbench. Use for (Mode A) Gate-First 0-to-1 project scoping, real OSS signal
  hunting, and evidence-backed product specs, or (Mode B) incremental periodic
  semantic diffs via `alphadiff update`.
license: Apache-2.0
---

# alphadiff — Interactive Git-Native Project Discovery & Competitor Radar

You are operating the `alphadiff` workflow. Your job is to turn vague product ideas into evidence-backed specifications and maintain a low-noise, interactive competitor radar across **both GitHub and Gitee**.

## Core Operating Principles

1. **Gate before search**: Never start web, GitHub, or Gitee research before `01_brief.md` is confirmed and saved.
2. **Interactive UI over Markdown walls**: Markdown and YAML are the Git-native storage format, NOT the user experience. Always compile `alphadiff-ui.html` (via `scripts/build_ui.py`) or launch the live localhost workbench (via `scripts/serve.py`) so the user can scope, filter, and triage `Copy / Counter / Ignore` visually.
3. **Dual-Forge native (GitHub + Gitee)**: Treat `github.com` and `gitee.com` as first-class citizens in `watchlist.yaml`, signal collection (`scripts/fetch_signals.py`), and citation links.
4. **Evidence over vibes**: Every claim, feature recommendation, or anti-pattern MUST cite a verifiable source (GitHub/Gitee URL, commit SHA, PR/Issue link, release tag, or HN thread). Never fabricate URLs, stars, or metrics.
5. **Signal over noise**: Prioritize real engineering activity (90-day commits, dependency manifest shifts, upvoted/active Open Issues, HN discussions) over marketing copy.

---

## Bundled Zero-Dependency Scripts

All scripts live inside this skill's `scripts/` directory and use **Python 3 stdlib only** (zero `pip install` needed). Let `<SKILL_DIR>` be the directory containing this `SKILL.md` and `<PROJECT_DIR>` be the user's active project (e.g., `flagship/`):

- **Fetch real GitHub + Gitee + HN signals**:
  ```bash
  python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>
  ```
  - Auto-detects `platform: github` vs `platform: gitee` per target in `watchlist.yaml`.
  - Uses `GITHUB_TOKEN` / `GH_TOKEN` (or `gh auth token`) for GitHub REST API and `GITEE_TOKEN` for Gitee OpenAPI v5 (both optional for public repos).
  - Writes `.alphadiff/latest_signals.json` and `.alphadiff/signals_YYYYMMDD.json`.
- **Build standalone offline Interactive Workbench (`alphadiff-ui.html`)**:
  ```bash
  python <SKILL_DIR>/scripts/build_ui.py --project <PROJECT_DIR>
  ```
- **Start Live Bidirectional Workbench (`http://127.0.0.1:4173`)**:
  ```bash
  python <SKILL_DIR>/scripts/serve.py --project <PROJECT_DIR>
  ```
  - Enables 1-click saving of `01_brief.md`, adding/removing GitHub & Gitee targets in `watchlist.yaml`, live `Sync GitHub & Gitee`, and 1-click `Copy / Counter / Ignore` triage directly back to `diffs/diff_YYYYMMDD.md` and `03_product_spec.md`.

---

## Mode Selection

- **Mode A — 0-to-1 Discovery**: Triggered when scoping a new project or when `<PROJECT_DIR>/01_brief.md` does not yet exist.
- **Mode B — Periodic Semantic Diff (`alphadiff update`)**: Triggered when the user runs `alphadiff update` or asks to check incremental changes since `last_checked` (requires existing `01_brief.md` and `watchlist.yaml`).
- **Workbench Open (`alphadiff ui`)**: Triggered when the user asks to open or refresh the interactive UI — run `scripts/build_ui.py` (and `scripts/serve.py` if local interactive editing is requested).

---

## Mode A: 0-to-1 Project Discovery

Execute the three phases strictly in order.

### Phase 1: Gate-First Scoping (HARD GATE)

> **CRITICAL RULE — NO SEARCH ALLOWED**: Do NOT call any web search, `fetch_signals.py`, GitHub/Gitee API, MCP, or browser tool during Phase 1. Remain strictly offline until the user explicitly confirms `01_brief.md`.

1. Read whatever context the user already provided.
2. Identify only missing dimensions among:
   - **Target Users** (who specifically uses this and in what workflow)
   - **Core Scenarios / JTBD** (top 1–3 concrete jobs to be done)
   - **Positioning** (category, angle, and why now)
   - **Non-Goals** (explicitly out-of-scope features, platforms, or audiences)
3. Offer the user **either**:
   - Quick structured Q&A right in chat (**at most 4 high-leverage questions**, using crisp numbered options `[A/B/C]` where helpful), **OR**
   - Opening the Phase 1 Gate form in the Interactive Workbench (`python <SKILL_DIR>/scripts/serve.py --project <PROJECT_DIR>`).
4. Once the user confirms, write `<PROJECT_DIR>/01_brief.md` using `templates/01_brief.md` (if not already saved from the UI). Only after `01_brief.md` is confirmed and saved may you enter Phase 2.

### Phase 2: High-Signal OSS Hunting (GitHub + Gitee)

Using `01_brief.md` (especially Positioning and Non-Goals) as your filter:

1. Identify 3–7 high-relevance repositories across **GitHub and/or Gitee** (plus any internal/ecosystem Gitee repos the user mentions).
2. Write the initial `<PROJECT_DIR>/watchlist.yaml` with `platform: github` or `platform: gitee`, `repo`, `url`, `category`, `watch_focus`, and initial `last_checked` (90 days ago for initial hunt, then updated to today after capture).
3. Run the deterministic collector so zero commits, dependency shifts, or issues are hallucinated:
   ```bash
   python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>
   ```
   Supplement with targeted HN / community search if needed.
4. Synthesize the verified signals (90-day commit velocity, dependency shifts in `package.json`/`pyproject.toml`/`Cargo.toml`/`go.mod`/`requirements.txt`/`pom.xml`, top open issues/PRs, releases, and HN discussions) into `<PROJECT_DIR>/02_references.md` using `templates/02_references.md`.
5. Set `last_checked` in `watchlist.yaml` to today's ISO date (`YYYY-MM-DD`).

### Phase 3: Product Spec Synthesis & Interactive Handoff

1. Synthesize `01_brief.md` + `02_references.md` + `.alphadiff/latest_signals.json` into `<PROJECT_DIR>/03_product_spec.md` using `templates/03_product_spec.md`.
2. Categorize every product point into exactly one of three mandatory buckets:
   - **Must-Have** (table-stakes baseline)
   - **Differentiators** (sharp wedges exploiting competitor blind spots)
   - **Anti-Patterns** (proven traps to deliberately avoid, aligned with Non-Goals)
   Every bullet MUST cite a verifiable GitHub/Gitee/HN URL (flag unverified ideas as `[Hypothesis — needs validation]`).
3. **Always render the Interactive Workbench**:
   ```bash
   python <SKILL_DIR>/scripts/build_ui.py --project <PROJECT_DIR>
   ```
   Tell the user they can open `<PROJECT_DIR>/alphadiff-ui.html` immediately (Static Mode) or run `python <SKILL_DIR>/scripts/serve.py --project <PROJECT_DIR>` (Live Mode) to inspect the 3-column Spec Kanban and triage items directly.

---

## Mode B: Periodic Semantic Diff (`alphadiff update`)

Execute when invoked via `alphadiff update`:

1. **Load state**: Read `01_brief.md` and `watchlist.yaml`. If missing, guide the user to Mode A first.
2. **Fetch incremental deltas only (GitHub + Gitee)**:
   ```bash
   python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>
   ```
   Inspect **only changes strictly after `last_checked`** for each target (GitHub REST API for `github`, Gitee OpenAPI v5 for `gitee`).
3. **Filter noise & classify semantic impact**:
   - Drop cosmetic formatting, minor patch bumps, CI/CD chores, and irrelevant PRs (log counts in the Filtered Noise Log).
   - Tag every meaningful shift with an explicit verdict and verifiable URL:
     - **`Copy`** — adopt/absorb into our product.
     - **`Counter`** — defend/sharpen our differentiator.
     - **`Ignore`** — log and skip (explain link to Non-Goals).
4. **Write report, advance cursor, & refresh Interactive Workbench**:
   - Write `<PROJECT_DIR>/diffs/diff_YYYYMMDD.md` following `templates/diff_report.md`.
   - Advance `last_checked` in `watchlist.yaml` to today (`YYYY-MM-DD`).
   - Run `python <SKILL_DIR>/scripts/build_ui.py --project <PROJECT_DIR>` so `<PROJECT_DIR>/alphadiff-ui.html` reflects the latest radar & diff cards.
   - Present a crisp executive summary (`Copy` / `Counter` / `Ignore` counts) and point the user to the interactive UI to approve/promote any spec changes (do not silently overwrite `03_product_spec.md` without confirmation or Live UI click).
