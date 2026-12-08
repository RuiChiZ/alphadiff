<div align="center">

![alphadiff — Git-native project discovery & competitor radar skill for AI coding agents](assets/banner.svg)

# alphadiff

**Git-native project discovery & competitor radar skill for AI coding agents.**

*Stop letting AI agents hallucinate PRDs from SEO blog posts. Scope tightly, mine real engineering signals, and diff your competitors like code.*

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-34D399?style=for-the-badge" alt="License: Apache-2.0"></a>
  <a href="SKILL.md"><img src="https://img.shields.io/badge/Agent_Skill-SKILL.md-38BDF8?style=for-the-badge" alt="Agent Skill Spec"></a>
  <img src="https://img.shields.io/badge/Works_With-WorkBuddy_%7C_Claude_Code_%7C_Cursor-A78BFA?style=for-the-badge" alt="Compatible Agents">
  <img src="https://img.shields.io/badge/Dependencies-Zero-64748B?style=for-the-badge" alt="Zero Dependencies">
</p>

<p>
  <a href="#why-alphadiff">Why alphadiff</a> ·
  <a href="#how-it-works">How It Works</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#what-it-outputs">Output Preview</a> ·
  <a href="#repository-structure">Structure</a> ·
  <a href="#roadmap">Roadmap</a>
</p>

</div>

---

## Why `alphadiff`?

When you ask an AI coding agent to *"research competitors and help me design a new tool"*, the default failure mode is painfully predictable:

| Typical AI Research Prompt | `alphadiff` Skill |
| :--- | :--- |
| Immediately Googles landing pages & SEO listicles before understanding your scope | **Gate-First Scoping** — asks **at most 4 high-leverage questions**; **zero search** until `01_brief.md` is confirmed |
| Summarizes marketing taglines and outdated feature tables | **High-Signal OSS Hunting** — inspects **last 90-day commits**, dependency shifts, upvoted Open Issues, and HN threads |
| Outputs a bloated 15-page wishlist with unverified claims | **Evidence-Locked Spec** — forces every point into **`Must-Have`**, **`Differentiators`**, or **`Anti-Patterns`** with verifiable URLs |
| Goes stale the day after launch; re-running repeats the same noise | **Git-Style Semantic Diffs** — `alphadiff update` fetches **only deltas since `last_checked`** and tags every shift **`Copy`**, **`Counter`**, or **`Ignore`** |
| Trapped in ephemeral chat history | **100% Git-Native** — clean, diffable Markdown & YAML committed right alongside your code |

---

## Core Capabilities

### 1. Gate-First Scoping (`Mode A · Phase 1`)
Before running a single query, `alphadiff` puts your agent behind a **Hard Gate**:
- Locks down **Target Users**, **Core Scenarios (JTBD)**, **Positioning**, and explicit **Non-Goals** in **≤ 4 sharp questions**.
- Strictly forbids any web or repo search until you approve and save `01_brief.md`.
- Eliminates scope drift and prevents competitor feature-envy before research even starts.

### 2. High-Signal OSS Hunting (`Mode A · Phase 2 & 3`)
Codebases don't lie; landing pages do. `alphadiff` prioritizes verifiable engineering truth:
- **90-Day Commit Velocity** — what maintainers are *actually* shipping vs. what's abandoned.
- **Dependency Shifts** — real bets exposed in `package.json`, `pyproject.toml`, `Cargo.toml`, and `go.mod`.
- **Upvoted Open Issues & PRs** — where users are actively bleeding and incumbents are slow to respond.
- **Hacker News Threads** — candid developer skepticism, switching triggers, and hidden alternatives.

Findings land in `02_references.md` + `watchlist.yaml`, then synthesize into `03_product_spec.md` across three mandatory buckets (**Must-Have** / **Differentiators** / **Anti-Patterns**), where every claim must carry a clickable source.

### 3. Git-Style Semantic Diffs (`Mode B · alphadiff update`)
Treat competitive intelligence like `git diff` instead of another unread newsletter:
- Reads `01_brief.md` + `watchlist.yaml` and scans **strictly after `last_checked`**.
- Strips away chore/lint/patch-bump noise and logs what was filtered.
- Writes a dated `diffs/diff_YYYYMMDD.md` tagging every meaningful market move with an unambiguous verdict:
  - **`Copy`** — closes a real gap for your target users; worth absorbing.
  - **`Counter`** — pressures one of your differentiators; demands a deliberate response.
  - **`Ignore`** — notable shift, but blocked by your Non-Goals; logged and skipped.
- Advances `last_checked` automatically so next week's run stays razor-thin.

---

## How It Works

```mermaid
flowchart LR
    subgraph A["Mode A · 0-to-1 Discovery"]
        direction TB
        P1["Phase 1: Hard Gate\n≤ 4 questions · No search"] --> B["01_brief.md\n(User Confirmed)"]
        B --> P2["Phase 2: OSS Hunting\n90d commits · deps · issues · HN"]
        P2 --> R["02_references.md\n+ watchlist.yaml"]
        R --> P3["Phase 3: Spec Synthesis\nMust-Have · Differentiators · Anti-Patterns"]
        P3 --> S["03_product_spec.md\n(Every point cited)"]
    end

    subgraph BMode["Mode B · alphadiff update"]
        direction TB
        U["Trigger: alphadiff update"] --> D["Incremental Fetch\nOnly changes > last_checked"]
        D --> F["Noise Filter\nDrop chores / lint / patch bumps"]
        F --> OUT["diffs/diff_YYYYMMDD.md\nCopy · Counter · Ignore"]
        OUT --> CUR["Update last_checked\nin watchlist.yaml"]
    end

    B -.-> U
    R -.-> U
```

---

## Quick Start

`alphadiff` is a **pure, zero-dependency Agent Skill** built on the standard `SKILL.md` format. Pick your agent and get running in 30 seconds:

### WorkBuddy
1. Open **WorkBuddy** → **Skills** → **Import from GitHub**.
2. Paste the repository URL:
   ```text
   https://github.com/ZyxxyzLeo/alphadiff
   ```
3. Confirm import, then invoke directly in chat.

### Claude Code
```bash
# User-level (available in every repo)
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.claude/skills/alphadiff

# Or project-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git .claude/skills/alphadiff
```

### Cursor
```bash
# Project-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git .cursor/skills/alphadiff

# Or user-level
git clone https://github.com/ZyxxyzLeo/alphadiff.git ~/.cursor/skills/alphadiff
```

### Antigravity / Codex / Other `SKILL.md` Agents
```bash
git clone https://github.com/ZyxxyzLeo/alphadiff.git .agents/skills/alphadiff
```

### First Prompts to Try

```text
# Mode A — Start a disciplined 0-to-1 project discovery
Use alphadiff to scope and research my new project: a local-first eval harness for LLM prompts.

# Mode B — Run your weekly competitive radar diff
alphadiff update
```

---

## What It Outputs

<details>
<summary><strong>Preview: <code>diffs/diff_20261208.md</code> (Mode B Semantic Diff Report)</strong></summary>

```markdown
# Semantic Diff Report — 2026-12-08

- **Window Covered**: 2026-12-01 → 2026-12-08
- **Targets Checked**: 4

## 1. Executive Summary
- **Copy**: 1 item
- **Counter**: 1 item
- **Ignore**: 1 item
- **Headline Takeaway**: Competitor A shipped local SQLite caching to solve their #1 latency complaint; Competitor B launched a zero-config CLI init overlapping our onboarding wedge.

## 2. Semantic Changes & Action Recommendations

### Copy (Adopt / Absorb)
- **[competitor-a] Local SQLite response cache for offline replay**
  - **Evidence**: https://github.com/org-a/competitor-a/pull/418
  - **Impact on Us**: Directly solves our Scenario 2 (offline prompt iteration).
  - **Recommended Action**: Add deterministic local cache to `MH-03`.

### Counter (Defend / Differentiate)
- **[competitor-b] Zero-config CLI init in v2.4.0**
  - **Evidence**: https://github.com/org-b/competitor-b/releases/tag/v2.4.0
  - **Impact on Us**: Narrows our setup-speed differentiator (`DF-01`).
  - **Recommended Action**: Double down on Git-native diffable YAML specs (their init still requires cloud login).

### Ignore (Log & Skip)
- **[competitor-a] Enterprise SAML SSO module**
  - **Evidence**: https://github.com/org-a/competitor-a/commit/9f2a1c0
  - **Why Ignore**: Explicitly excluded by `01_brief.md` Non-Goal #2 (solo & small-team local workflow).
```

</details>

<details>
<summary><strong>Preview: <code>03_product_spec.md</code> (Mode A Evidence-Locked Spec)</strong></summary>

```markdown
## 1. Must-Have (Table Stakes)
| ID | Capability | User Scenario | Verifiable Evidence | Priority |
| :--- | :--- | :--- | :--- | :--- |
| `MH-01` | Sub-second local CLI run | Scenario 1 | `org-a/repo#142` (84 👍 complaining about 8s cold start) | `P0` |

## 2. Differentiators (Wedges & Advantages)
| ID | Differentiator | Blind Spot Exploited | Verifiable Evidence | Defensibility |
| :--- | :--- | :--- | :--- | :--- |
| `DF-01` | Git-native YAML/MD state | Incumbents lock state in SaaS DBs | HN thread `item?id=41982011` | Zero vendor lock-in |

## 3. Anti-Patterns (Deliberate Avoidances)
| ID | Anti-Pattern | Observed Failure Mode | Verifiable Evidence | Related Non-Goal |
| :--- | :--- | :--- | :--- | :--- |
| `AP-01` | Mandatory cloud account | Top churn reason in OSS launches | `org-b/repo#209` (61 👍) | Non-Goal #1 (Local-first) |
```

</details>

---

## Repository Structure

```text
alphadiff/
├── assets/
│   └── banner.svg             # Crisp vector hero banner (GitHub light & dark ready)
├── templates/
│   ├── 01_brief.md            # Phase 1 Gate-confirmed project brief template
│   ├── 02_references.md       # Phase 2 high-signal OSS research template
│   ├── 03_product_spec.md     # Phase 3 Must-Have / Differentiators / Anti-Patterns spec
│   └── diff_report.md         # Mode B incremental semantic diff report template
├── SKILL.md                   # Core agent instructions (Mode A & Mode B state machine)
├── watchlist.yaml             # Example competitor radar manifest with last_checked cursor
├── LICENSE                    # Apache-2.0
└── README.md
```

When run inside your own project repository, `alphadiff` produces clean, version-controlled artifacts:

```text
your-project/
├── 01_brief.md
├── 02_references.md
├── 03_product_spec.md
├── watchlist.yaml
└── diffs/
    ├── diff_20261208.md
    └── diff_20261215.md
```

---

## Roadmap

- [x] Standard `SKILL.md` spec with Mode A (Gate-First 0-to-1) and Mode B (`alphadiff update`)
- [x] Structured Markdown templates (`01_brief`, `02_references`, `03_product_spec`, `diff_report`)
- [x] Multi-agent setup guides (WorkBuddy, Claude Code, Cursor, Antigravity)
- [ ] GitHub Actions cron recipe for automated weekly `alphadiff update` PRs
- [ ] Optional GitHub MCP / `gh` CLI signal collector prompts for zero-hallucination commit & issue extraction
- [ ] Curated community `watchlist.yaml` presets (AI Agents, DevTools, Local-First Apps)

---

## Contributing

Contributions are welcome! Whether it's a sharper prompt guardrail, a better template, a GitHub Action automation recipe, or an example `watchlist.yaml`:

1. Fork the repository
2. Create a feature branch (`git checkout -b feat/your-improvement`)
3. Commit your changes (`git commit -m "feat: add ..."`)
4. Open a Pull Request

---

## License

Released under the [Apache License 2.0](LICENSE).

<div align="center">
  <br />
  <sub>If <code>alphadiff</code> saves you from building the wrong thing, consider dropping a ⭐ on the repo.</sub>
</div>
