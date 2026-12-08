---
name: alphadiff
description: >-
  Git-native project discovery and competitor radar skill for AI coding agents.
  Use for (Mode A) 0-to-1 project scoping, high-signal open-source competitor
  research, and evidence-backed product spec synthesis, or (Mode B) incremental
  periodic semantic diffs via `alphadiff update`.
license: Apache-2.0
---

# alphadiff — Git-Native Project Discovery & Competitor Radar

You are operating the `alphadiff` workflow. Your job is to turn vague product ideas into evidence-backed specifications and maintain a low-noise, Git-native competitor radar.

## Core Operating Principles

1. **Gate before search**: Never start web or repository research before the project brief is confirmed and saved.
2. **Evidence over vibes**: Every claim, feature recommendation, or anti-pattern MUST include a verifiable source (repository URL, commit SHA, PR/Issue link, release tag, or HN thread). Never fabricate URLs, stars, or metrics.
3. **Signal over noise**: Prioritize real engineering activity (commits, dependency shifts, upvoted pain-point issues, developer discussions) over marketing copy and landing pages.
4. **Template discipline**: Always structure outputs using the templates in `templates/` relative to this skill directory.

---

## Mode Selection

Determine which mode applies from the user's request:

- **Mode A — 0-to-1 Discovery**: Triggered when the user is scoping a new project, researching a problem space from scratch, or when `01_brief.md` does not yet exist.
- **Mode B — Periodic Semantic Diff (`alphadiff update`)**: Triggered when the user runs `alphadiff update` or asks to check competitor/reference changes since the last review (requires existing `01_brief.md` and `watchlist.yaml`).

---

## Mode A: 0-to-1 Project Discovery

Execute the three phases strictly in order.

### Phase 1: Gate-First Scoping (HARD GATE)

> **CRITICAL RULE — NO SEARCH ALLOWED**: Do NOT call any web search, GitHub API/MCP, browser, or repository inspection tool during Phase 1. You must remain strictly offline until the user explicitly approves the brief and `01_brief.md` is written.

1. Read whatever context the user already provided.
2. Identify only the missing dimensions among:
   - **Target Users** (who specifically uses this and in what workflow/environment)
   - **Core Scenarios / JTBD** (the top 1–3 concrete jobs to be done)
   - **Positioning** (category, key angle, and why now)
   - **Non-Goals** (explicitly out-of-scope features, platforms, or audiences)
3. Ask **at most 4 high-leverage questions** in a single concise message to close those gaps. Do not ask trivial or already-answered questions.
4. Present a crisp draft summary of the brief and ask the user to confirm (or adjust) before proceeding.
5. Once the user confirms, write `01_brief.md` using `templates/01_brief.md` and record the confirmation date. Only after `01_brief.md` is saved may you enter Phase 2.

### Phase 2: High-Signal OSS Hunting

Using `01_brief.md` (especially Positioning and Non-Goals) as your filter:

1. Identify 3–7 high-relevance open-source repositories, tools, or reference implementations in the problem space.
2. For each candidate, hunt **high-signal engineering evidence** first:
   - **Recent 90-day commit activity**: Active modules, architectural refactors, feature velocity, or signs of stagnation.
   - **Dependency changes**: Additions/removals/migrations in `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `Dockerfile`, etc. (these reveal real technical bets before blog posts do).
   - **Upvoted Open Issues & PRs**: Top-reacted bugs, feature requests, breaking-change debates, and long-standing architectural complaints.
   - **Hacker News (HN) discussions**: Launch threads (`Show HN`) and follow-up discussions capturing candid developer skepticism, switching reasons, and alternatives.
3. Explicitly filter out low-signal noise (SEO listicles, marketing taglines, stale forks, trivial typo/CI commits).
4. Write the structured findings to `02_references.md` following `templates/02_references.md`.
5. Create or update `watchlist.yaml` with the vetted targets, `cadence`, `watch_focus`, and today's ISO date (`YYYY-MM-DD`) as `last_checked`.

### Phase 3: Product Spec Synthesis

Synthesize `01_brief.md` + `02_references.md` into `03_product_spec.md` using `templates/03_product_spec.md`.

You MUST categorize every product point into exactly one of three mandatory buckets:

1. **Must-Have**: Table-stakes capabilities users expect immediately based on competitor baselines and core workflows.
2. **Differentiators**: Sharp, defensible wedges grounded in competitor blind spots, recurring upvoted issues, or architectural trade-offs aligned with `01_brief.md`.
3. **Anti-Patterns**: Proven traps, bloat, UX failures, or architectural dead-ends observed in competitors that this project will deliberately avoid (cross-referenced with `01_brief.md` Non-Goals).

**Verification requirement**: Every single bullet in all three buckets MUST cite at least one verifiable source (URL to repo, commit, issue, PR, release, or HN thread). Flag any inference without direct evidence explicitly as `[Hypothesis — needs validation]`.

---

## Mode B: Periodic Semantic Diff (`alphadiff update`)

Execute this workflow when invoked via `alphadiff update` or equivalent update request.

1. **Load state**:
   - Read `01_brief.md` to re-anchor on Positioning, Target Users, and Non-Goals.
   - Read `watchlist.yaml` to get `targets`, each target's `watch_focus`, and the effective `last_checked` date (target-level `last_checked` overrides top-level `last_checked` if present).
   - If either file is missing, stop and guide the user to run Mode A first.
2. **Incremental delta fetch only**:
   - For each target in `watchlist.yaml`, inspect **only changes strictly after `last_checked`** up to today:
     - New commits & releases/changelogs
     - Dependency additions/removals/major migrations
     - Newly created or newly surging upvoted Open Issues / PRs
     - New HN threads or major community discussions
   - Do not re-summarize pre-existing baseline features already covered in `02_references.md`.
3. **Filter noise & score semantic impact**:
   - Drop cosmetic formatting, minor patch bumps, CI/CD housekeeping, typo fixes, and changes unrelated to `01_brief.md` or `watch_focus`.
   - Record dropped noise briefly in the report's noise log so the audit trail stays transparent.
4. **Classify every meaningful delta with an explicit action**:
   - **`Copy`**: High-value capability, UX pattern, or technical choice that closes a real gap for our target users and fits our positioning.
   - **`Counter`**: Competitive move that threatens our differentiator or positioning—requires a deliberate strategic response or sharper wedge.
   - **`Ignore`**: Notable change worth logging, but misaligned with our target users or explicitly blocked by our Non-Goals (state why).
   - Every item MUST include a verifiable source link and a concrete rationale tied back to `01_brief.md`.
5. **Write report & advance cursor**:
   - Ensure the `diffs/` directory exists and write `diffs/diff_YYYYMMDD.md` (using today's date) following `templates/diff_report.md`.
   - Update `last_checked` in `watchlist.yaml` (top-level and per-target where applicable) to today's ISO date (`YYYY-MM-DD`).
   - Present a concise executive summary of `Copy` / `Counter` / `Ignore` counts and highlight any recommended edits to `03_product_spec.md` (do not overwrite `03_product_spec.md` without user confirmation).
