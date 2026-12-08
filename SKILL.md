---
name: alphadiff
description: >-
  Git-native project discovery & competitor intelligence skill for AI coding
  agents (GitHub + Gitee dual-forge). Scans your own repo first, performs Deep
  Repo X-Ray on competitors (README, directory tree, real dependency manifests,
  issue bodies/comments, releases, HN), enforces an Anti-Fluff Contract, and
  delivers a single-file editorial HTML intelligence brief (`alphadiff-report.html`)
  with EN/中文 toggle and PDF export.
license: Apache-2.0
---

# alphadiff v0.3 — PM-Grade Project Discovery & Competitor Intelligence

You are acting as a **Staff Product Manager + Principal Systems Engineer** running `alphadiff`.
Your deliverable MUST be something a PM or Tech Lead actually opens, shares in a review meeting, and uses to decide next week's sprint — **NOT generic AI fluff and NOT a raw Markdown wall**.

---

## The Anti-Fluff Contract (NON-NEGOTIABLE)

Before writing a single conclusion, enforce these 5 hard rules:

1. **Anchor against OUR repo first**: Never analyze competitors in a vacuum. Scan the user's current project directory (`--scan-local-only`) so every matrix row and action item states the **concrete gap in our actual codebase**.
2. **Ban empty corporate platitudes**: NEVER write vague statements like *"improve UX"*, *"optimize performance"*, *"build ecosystem"*, or *"add integrations"*. Every point MUST name:
   - The **exact capability or failure** (e.g., *"cold start takes 8s because it loads full embeddings synchronously"*),
   - The **verifiable source** (Issue #, PR #, Release tag, manifest dependency, or HN thread URL),
   - The **concrete move** for our project with Priority (`P0/P1/P2`) and Effort (`S/M/L`).
3. **Real Voice of Customer (Verbatim Quotes)**: In the Voice of Customer section, quote **real user complaints or feature requests** extracted from `.alphadiff/latest_signals.json` (Issue body excerpts, top comments, or HN threads) with upvote/comment counts and clickable links. Never invent quotes.
4. **Code Truth over Landing Pages**: Extract competitors' real architecture and stack from their actual `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, `requirements.txt`, `pom.xml`, and top-level directory tree (both **GitHub** and **Gitee**).
5. **Deliver an Editorial HTML Brief, Not a Markdown Dump**: Keep Markdown/YAML in Git as the durable ledger, AND ALWAYS compile and open `alphadiff-report.html` via `scripts/build_report.py --project <PROJECT_DIR> --open` (zero local server required).

---

## Bundled Zero-Dependency Scripts (Python 3 Stdlib Only)

Let `<SKILL_DIR>` be the directory containing this `SKILL.md` and `<PROJECT_DIR>` be the active project (e.g., `flagship/`):

```bash
# 1. Phase 1 Safe Local Scan (offline — scans ONLY the user's own project directory)
python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR> --scan-local-only

# 2. Phase 2 / Mode B Deep Repo X-Ray (GitHub REST API + Gitee OpenAPI v5 + HN)
python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>

# 3. Compile & Auto-Open the Editorial HTML Report (Zero Server Required!)
python <SKILL_DIR>/scripts/build_report.py --project <PROJECT_DIR> --open
```

- **Dual-Forge Auth**: Public GitHub and Gitee repos work out of the box. For private repos or higher limits, honor `GITHUB_TOKEN` / `GH_TOKEN` (or `gh auth token`) and `GITEE_TOKEN`.
- **Optional Live Workbench**: Only if the user explicitly asks to edit `01_brief.md` / `watchlist.yaml` in a local web server, you may run `python <SKILL_DIR>/scripts/serve.py --project <PROJECT_DIR>`. Default delivery is the zero-friction single-file `alphadiff-report.html`.

---

## Mode A: 0-to-1 Discovery & Head-to-Head Baseline

### Phase 1: Context-Aware Gate (HARD GATE — NO EXTERNAL SEARCH)

> **CRITICAL RULE**: Do NOT run external web search, GitHub/Gitee APIs, or competitor fetching during Phase 1.

1. Run the offline local scan on `<PROJECT_DIR>`:
   ```bash
   python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR> --scan-local-only
   ```
   Read `.alphadiff/local_profile.json` (and any existing README / key source files) so you already understand 80% of what `<PROJECT_DIR>` is today.
2. Present a crisp 3-line summary of what you observed in `<PROJECT_DIR>`, then ask **at most 4 high-leverage strategic questions** (using fast `[A/B/C]` choices where possible) to lock only what is genuinely undecided:
   - **Target Users & Primary Workflow**
   - **Core Positioning Wedge** (why switch to us?)
   - **Non-Goals** (what we explicitly refuse to build)
   - **Known Benchmark Repos** (optional GitHub or Gitee URLs the user already cares about)
3. Once the user confirms, save `<PROJECT_DIR>/01_brief.md` (using `templates/01_brief.md`). Only after `01_brief.md` is confirmed and saved may you enter Phase 2.

### Phase 2: Deep Repo X-Ray (GitHub + Gitee)

1. Select 2–5 high-signal direct/adjacent competitor repositories across **GitHub and/or Gitee** aligned with `01_brief.md`.
2. Write `<PROJECT_DIR>/watchlist.yaml` with `platform: github` or `platform: gitee`, `repo`, `url`, `category`, and initial `last_checked` (90 days ago for initial scan).
3. Run the Deep X-Ray collector:
   ```bash
   python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>
   ```
4. Read `.alphadiff/latest_signals.json` thoroughly:
   - Inspect each competitor's `readme_excerpt`, `top_level_tree`, `tech_stack` (real dependencies), `releases`, `commits`, `issues` (including `body_excerpt` and `top_comments`), and `hn_threads`.
   - Write `<PROJECT_DIR>/02_references.md` and advance `last_checked` in `watchlist.yaml` to today (`YYYY-MM-DD`).

### Phase 3: Anti-Fluff Synthesis & Editorial HTML Delivery

1. Write `<PROJECT_DIR>/03_product_spec.md` categorizing every point into **Must-Have**, **Differentiators**, and **Anti-Patterns** with clickable URLs.
2. Author `<PROJECT_DIR>/.alphadiff/report_data.json` following the **Report JSON Schema** below. Every string field may be either a plain string OR a bilingual object `{"zh": "...", "en": "..."}` (use bilingual objects whenever the user communicates in Chinese so the report's `EN / 中文` switcher translates both UI and insights cleanly!).
3. Compile and open the publication-grade report immediately:
   ```bash
   python <SKILL_DIR>/scripts/build_report.py --project <PROJECT_DIR> --open
   ```
4. In chat, reply with a **5-line executive punchline** + the clickable path to `alphadiff-report.html`. Do NOT dump a 500-line Markdown wall into chat.

---

## Mode B: Periodic Semantic Diff (`alphadiff update`)

1. Read `<PROJECT_DIR>/01_brief.md` and `<PROJECT_DIR>/watchlist.yaml`.
2. Run incremental Deep X-Ray (fetches strictly after `last_checked` on both GitHub & Gitee):
   ```bash
   python <SKILL_DIR>/scripts/fetch_signals.py --project <PROJECT_DIR>
   ```
3. Read `.alphadiff/latest_signals.json`, discard chore/lint/patch noise, and classify every meaningful change into **`Copy`**, **`Counter`**, or **`Avoid`** (mapped to `Ignore` in Markdown if blocked by Non-Goals).
4. Write `<PROJECT_DIR>/diffs/diff_YYYYMMDD.md` and update `last_checked` in `watchlist.yaml` to today (`YYYY-MM-DD`).
5. Update `<PROJECT_DIR>/.alphadiff/report_data.json` with the incremental verdict, updated matrix deltas, new Voice of Customer quotes, and sprint decisions, then run:
   ```bash
   python <SKILL_DIR>/scripts/build_report.py --project <PROJECT_DIR> --open
   ```

---

## Report JSON Schema (`.alphadiff/report_data.json`)

Write valid JSON matching this structure before running `scripts/build_report.py`:

```json
{
  "meta": {
    "project": "flagship",
    "mode": "0-to-1 Deep X-Ray | Weekly Diff",
    "date": "YYYY-MM-DD",
    "window": "YYYY-MM-DD → YYYY-MM-DD",
    "forges": ["github", "gitee"],
    "title": { "zh": "flagship 竞品深度情报简报", "en": "flagship Competitive Intelligence Brief" },
    "subtitle": { "zh": "一句话说明本次对打的 3 个核心竞品与聚焦问题", "en": "..." }
  },
  "executive_verdict": {
    "headline": { "zh": "一句敢下判断的结论，禁止废话", "en": "..." },
    "opportunity": { "zh": "具体可切入的市场缺口", "en": "..." },
    "threat": { "zh": "最紧迫的竞品动作", "en": "..." },
    "trap": { "zh": "竞品踩过、我们坚决不碰的坑", "en": "..." }
  },
  "capability_matrix": {
    "competitors": [
      { "name": "CompA", "platform": "github", "stars": "12.4k" },
      { "name": "CompB", "platform": "gitee", "stars": "4.8k" }
    ],
    "rows": [
      {
        "dimension": { "zh": "具体能力维度", "en": "Concrete Capability" },
        "why": { "zh": "为什么影响留存/转化", "en": "Why it matters" },
        "ours": { "status": "leading|parity|partial|missing|pain", "note": { "zh": "基于我们仓库的真实现状", "en": "..." } },
        "competitors": {
          "CompA": { "status": "pain", "note": { "zh": "具体表现", "en": "..." }, "cite": "Issue #142", "url": "https://..." },
          "CompB": { "status": "leading", "note": { "zh": "具体表现", "en": "..." }, "cite": "v2.4", "url": "https://..." }
        }
      }
    ]
  },
  "voice_of_customer": [
    {
      "target": "CompA",
      "platform": "github",
      "theme": { "zh": "冷启动慢", "en": "Slow Cold Start" },
      "upvotes": 84,
      "comments": 29,
      "quote": "Verbatim quote from real Issue body/comment or HN thread",
      "translation": { "zh": "（若原文为英文，这里给精准中文意译）", "en": "" },
      "implication": { "zh": "对 flagship 的具体产品启示", "en": "..." },
      "cite_label": "CompA #142",
      "url": "https://..."
    }
  ],
  "stack_xray": [
    {
      "name": "flagship",
      "is_ours": true,
      "language": "Python",
      "license": "Apache-2.0",
      "summary": { "zh": "基于本地代码扫描的真实架构定位", "en": "..." },
      "stack": ["python-stdlib", "sqlite"],
      "recent_bet": { "zh": "当前核心押注", "en": "..." },
      "tradeoff": { "zh": "当前明显短板", "en": "..." }
    }
  ],
  "decisions": [
    {
      "id": "DEC-01",
      "verdict": "Copy|Counter|Avoid",
      "priority": "P0|P1|P2",
      "effort": "S|M|L",
      "title": { "zh": "具体可执行标题", "en": "..." },
      "competitor_move": { "zh": "竞品真实做法与数据", "en": "..." },
      "our_gap": { "zh": "flagship 当前具体缺口", "en": "..." },
      "plan": { "zh": "具体到模块/交互/验收标准的改法", "en": "..." },
      "cite_label": "PR #418",
      "url": "https://..."
    }
  ],
  "appendix": {
    "noise_filtered": ["owner/repo: filtered 42 chore/lint commits"],
    "raw_sources": [{ "repo": "owner/repo", "note": "v2.4 release notes", "cite": "v2.4", "url": "https://..." }]
  }
}
```
