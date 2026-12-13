#!/usr/bin/env python3
"""Zero-dependency state parser & writer for alphadiff Markdown/YAML/JSON artifacts.

Reads and updates:
  - 01_brief.md
  - 02_references.md
  - 03_product_spec.md
  - watchlist.yaml
  - diffs/diff_YYYYMMDD.md
  - .alphadiff/latest_signals.json
  - .alphadiff/triage_state.json
"""

from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
from typing import Any


def today_iso() -> str:
    return dt.date.today().isoformat()


def today_compact() -> str:
    return dt.date.today().strftime("%Y%m%d")


def detect_platform(url: str = "", platform: str = "") -> str:
    p = (platform or "").strip().lower()
    if p in ("github", "gitee"):
        return p
    u = (url or "").strip().lower()
    if "gitee.com" in u or "gitee" in p:
        return "gitee"
    return "github"


def infer_repo_from_url(url: str) -> str:
    m = re.search(r"(?:github\.com|gitee\.com)[/:]([^/\s]+/[^/\s#?]+)", url or "")
    if not m:
        return ""
    repo = m.group(1)
    if repo.endswith(".git"):
        repo = repo[:-4]
    return repo.strip("/")


def _unquote(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        if s.startswith('"'):
            try:
                return json.loads(s)
            except ValueError:
                pass
        return s[1:-1]
    return s


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for i, ch in enumerate(line):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if i == 0 or line[i - 1].isspace():
                return line[:i].rstrip()
    return line.rstrip()


def _yaml_quote(val: str) -> str:
    escaped = str(val).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


# ---------------------------------------------------------------------------
# watchlist.yaml parser & writer (stdlib-only, handles alphadiff schema)
# ---------------------------------------------------------------------------

def parse_watchlist_yaml(text: str) -> dict[str, Any]:
    data: dict[str, Any] = {
        "project": {
            "name": "",
            "brief": "./01_brief.md",
            "references": "./02_references.md",
            "spec": "./03_product_spec.md",
        },
        "cadence": "weekly",
        "last_checked": "",
        "watch_focus": [],
        "targets": [],
    }
    section: str | None = None
    current_target: dict[str, Any] | None = None
    target_list_key: str | None = None

    for raw_line in text.splitlines():
        cleaned = _strip_inline_comment(raw_line)
        if not cleaned.strip():
            continue
        indent = len(cleaned) - len(cleaned.lstrip(" "))
        stripped = cleaned.strip()

        if indent == 0:
            current_target = None
            target_list_key = None
            if ":" in stripped:
                k, v = stripped.split(":", 1)
                k = k.strip()
                v = v.strip()
                if k in ("project", "watch_focus", "targets"):
                    section = k
                    if v and k not in ("project", "targets", "watch_focus"):
                        data[k] = _unquote(v)
                else:
                    section = None
                    data[k] = _unquote(v)
            continue

        if section == "project" and ":" in stripped:
            k, v = stripped.split(":", 1)
            data["project"][k.strip()] = _unquote(v)
            continue

        if section == "watch_focus" and stripped.startswith("- "):
            data["watch_focus"].append(_unquote(stripped[2:]))
            continue

        if section == "targets":
            if stripped.startswith("- ") and indent <= 4:
                current_target = {
                    "name": "",
                    "platform": "",
                    "repo": "",
                    "url": "",
                    "category": "direct-competitor",
                    "last_checked": "",
                    "watch_focus": [],
                    "notes": "",
                    "api_base": "",
                }
                data["targets"].append(current_target)
                target_list_key = None
                rest = stripped[2:].strip()
                if ":" in rest:
                    k, v = rest.split(":", 1)
                    current_target[k.strip()] = _unquote(v)
            elif current_target is not None:
                if stripped.startswith("- ") and target_list_key:
                    current_target.setdefault(target_list_key, []).append(_unquote(stripped[2:]))
                elif ":" in stripped:
                    k, v = stripped.split(":", 1)
                    k = k.strip()
                    v = v.strip()
                    if v == "":
                        target_list_key = k
                        current_target.setdefault(k, [])
                    else:
                        target_list_key = None
                        current_target[k] = _unquote(v)

    # Normalize platform and repo on all targets
    for t in data["targets"]:
        if not t.get("repo") and t.get("url"):
            t["repo"] = infer_repo_from_url(t["url"])
        t["platform"] = detect_platform(t.get("url", ""), t.get("platform", ""))
        if not t.get("url") and t.get("repo"):
            host = "https://gitee.com" if t["platform"] == "gitee" else "https://github.com"
            t["url"] = f"{host}/{t['repo']}"
        if not t.get("name") and t.get("repo"):
            t["name"] = t["repo"].split("/")[-1]
        if not isinstance(t.get("watch_focus"), list):
            t["watch_focus"] = []

    return data


def dump_watchlist_yaml(data: dict[str, Any]) -> str:
    proj = data.get("project") or {}
    lines: list[str] = [
        "# alphadiff Watchlist Configuration",
        "# Supports both GitHub (platform: github) and Gitee (platform: gitee) targets.",
        "# Used by `alphadiff update` (Mode B) and `scripts/fetch_signals.py`.",
        "",
        "project:",
        f"  name: {_yaml_quote(proj.get('name', 'my-project'))}",
        f"  brief: {_yaml_quote(proj.get('brief', './01_brief.md'))}",
        f"  references: {_yaml_quote(proj.get('references', './02_references.md'))}",
        f"  spec: {_yaml_quote(proj.get('spec', './03_product_spec.md'))}",
        "",
        f"cadence: {_yaml_quote(data.get('cadence', 'weekly'))} # daily | weekly | biweekly | monthly",
        f"last_checked: {_yaml_quote(data.get('last_checked', today_iso()))} # Global cursor (YYYY-MM-DD)",
        "",
        "watch_focus:",
    ]
    focus_list = data.get("watch_focus") or [
        "architecture-and-runtime",
        "dependency-shifts",
        "top-upvoted-open-issues",
        "hn-developer-sentiment",
    ]
    for item in focus_list:
        lines.append(f"  - {_yaml_quote(item)}")

    lines.append("")
    lines.append("targets:")
    targets = data.get("targets") or []
    for t in targets:
        platform = detect_platform(t.get("url", ""), t.get("platform", ""))
        repo = t.get("repo") or infer_repo_from_url(t.get("url", ""))
        host = "https://gitee.com" if platform == "gitee" else "https://github.com"
        url = t.get("url") or (f"{host}/{repo}" if repo else "")
        name = t.get("name") or (repo.split("/")[-1] if repo else "unnamed")
        lines.append(f"  - name: {_yaml_quote(name)}")
        lines.append(f"    platform: {_yaml_quote(platform)}")
        lines.append(f"    repo: {_yaml_quote(repo)}")
        lines.append(f"    url: {_yaml_quote(url)}")
        lines.append(f"    category: {_yaml_quote(t.get('category', 'direct-competitor'))}")
        lines.append(f"    last_checked: {_yaml_quote(t.get('last_checked') or data.get('last_checked', today_iso()))}")
        if t.get("api_base"):
            lines.append(f"    api_base: {_yaml_quote(t['api_base'])}")
        t_focus = t.get("watch_focus") or ["commits-and-releases", "package-dependencies", "upvoted-issues"]
        lines.append("    watch_focus:")
        for f_item in t_focus:
            lines.append(f"      - {_yaml_quote(f_item)}")
        if t.get("notes"):
            lines.append(f"    notes: {_yaml_quote(t['notes'])}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def load_watchlist(root: Path) -> dict[str, Any]:
    path = root / "watchlist.yaml"
    if not path.exists():
        return {
            "exists": False,
            "project": {
                "name": root.name,
                "brief": "./01_brief.md",
                "references": "./02_references.md",
                "spec": "./03_product_spec.md",
            },
            "cadence": "weekly",
            "last_checked": "",
            "watch_focus": [
                "architecture-and-runtime",
                "dependency-shifts",
                "top-upvoted-open-issues",
                "hn-developer-sentiment",
            ],
            "targets": [],
        }
    parsed = parse_watchlist_yaml(path.read_text(encoding="utf-8"))
    parsed["exists"] = True
    return parsed


def save_watchlist(root: Path, data: dict[str, Any]) -> Path:
    path = root / "watchlist.yaml"
    path.write_text(dump_watchlist_yaml(data), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 01_brief.md parser & writer
# ---------------------------------------------------------------------------

def _extract_section(text: str, heading_pattern: str) -> str:
    m = re.search(rf"(?im)^##\s+(?:{heading_pattern}).*$", text)
    if not m:
        return ""
    start = m.end()
    nxt = re.search(r"(?m)^##\s+", text[start:])
    body = text[start : start + nxt.start()] if nxt else text[start:]
    return body.strip()


def _extract_bullets(block: str) -> list[str]:
    items: list[str] = []
    for line in block.splitlines():
        m = re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)$", line)
        if m:
            items.append(m.group(1).strip())
    return items


def load_brief(root: Path) -> dict[str, Any]:
    path = root / "01_brief.md"
    if not path.exists():
        return {
            "exists": False,
            "project_name": root.name,
            "date": today_iso(),
            "status": "Draft (Gate Locked)",
            "confirmed": False,
            "positioning": "",
            "target_users": [],
            "core_scenarios": [],
            "non_goals": [],
            "decision": "",
            "time_budget": "",
            "constraints": "",
            "success_signal": "",
            "raw": "",
        }
    raw = path.read_text(encoding="utf-8")

    def meta(label: str, default: str = "") -> str:
        m = re.search(rf"(?im)^\s*-\s+\*\*{re.escape(label)}\*\*:[ \t]*`?([^`\n]+)`?", raw)
        return m.group(1).strip() if m else default

    status = meta("Status", "Draft")
    confirmed = bool(re.match(r"^(confirmed\b|已确认|passed\b)", status, re.I))

    pos_block = _extract_section(raw, r"1\.\s*One-Line Positioning|Positioning")
    pos_lines = [ln.lstrip("> ").strip() for ln in pos_block.splitlines() if ln.strip()]
    positioning = " ".join(pos_lines)

    users = _extract_bullets(_extract_section(raw, r"2\.\s*Target Users|Target Users"))
    scenarios = _extract_bullets(_extract_section(raw, r"3\.\s*Core Scenarios|Core Scenarios"))
    non_goals = _extract_bullets(_extract_section(raw, r"4\.\s*Non-Goals|Non-Goals"))

    cons_block = _extract_section(raw, r"5\.\s*Constraints|Constraints")
    constraints = ""
    success_signal = ""
    for line in cons_block.splitlines():
        if "Technical" in line or "Constraint" in line:
            constraints = line.split(":", 1)[-1].strip().strip("`")
        elif "Success" in line:
            success_signal = line.split(":", 1)[-1].strip().strip("`")

    return {
        "exists": True,
        "project_name": meta("Project Name", root.name),
        "date": meta("Date", today_iso()),
        "status": status,
        "confirmed": confirmed,
        "positioning": positioning,
        "target_users": users,
        "core_scenarios": scenarios,
        "non_goals": non_goals,
        "decision": meta("Decision"),
        "time_budget": meta("Time budget"),
        "constraints": constraints,
        "success_signal": success_signal,
        "raw": raw,
    }


def save_brief(root: Path, payload: dict[str, Any]) -> Path:
    project_name = (payload.get("project_name") or root.name).strip()
    date_str = (payload.get("date") or today_iso()).strip()
    confirmed = bool(payload.get("confirmed", False))
    status = "Confirmed (Phase 1 Gate passed)" if confirmed else "Draft"
    positioning = (payload.get("positioning") or "").strip()

    def _to_list(v: Any) -> list[str]:
        if isinstance(v, list):
            return [str(x).strip() for x in v if str(x).strip()]
        if isinstance(v, str):
            return [ln.strip().lstrip("-* ").strip() for ln in v.splitlines() if ln.strip()]
        return []

    users = _to_list(payload.get("target_users"))
    scenarios = _to_list(payload.get("core_scenarios"))
    non_goals = _to_list(payload.get("non_goals"))
    constraints = (payload.get("constraints") or "Local-first, Git-native, zero-backend").strip()
    success_signal = (payload.get("success_signal") or "").strip()

    lines = [
        "# 01 — Project Brief",
        "",
        f"- **Project Name**: `{project_name}`",
        f"- **Date**: `{date_str}`",
        f"- **Status**: `{status}`",
        "",
        "---",
        "",
        "## 1. One-Line Positioning",
        "",
        f"> {positioning or 'Define clear positioning before unlocking Phase 2.'}",
        "",
        "## 2. Target Users",
        "",
    ]
    for u in users or ["Primary Persona: TBD"]:
        lines.append(f"- {u}")
    lines += ["", "## 3. Core Scenarios (Jobs to Be Done)", ""]
    for idx, sc in enumerate(scenarios or ["Scenario 1: TBD"], 1):
        sc_clean = re.sub(r"^\d+\.\s*", "", sc)
        lines.append(f"{idx}. {sc_clean}")
    lines += ["", "## 4. Non-Goals (Explicitly Out of Scope)", ""]
    for ng in non_goals or ["Explicitly list what this project will NOT build."]:
        lines.append(f"- {ng}")
    lines += [
        "",
        "## 5. Constraints & Success Criteria",
        "",
        f"- **Decision**: {payload.get('decision') or ''}",
        f"- **Time budget**: {payload.get('time_budget') or ''}",
        f"- **Technical / Distribution Constraints**: {constraints}",
        f"- **30-Day / v0.1 Success Signal**: {success_signal or 'TBD'}",
        "",
        "---",
        "",
        "## Gate Confirmation Log",
        "",
        f"- **Confirmed by User**: `{date_str if confirmed else 'Pending'}`",
        f"- **Updated Via**: `alphadiff Interactive Workbench`",
        "",
    ]
    path = root / "01_brief.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 03_product_spec.md parser & mutator
# ---------------------------------------------------------------------------

def _parse_md_table(block: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    table_lines = [ln.strip() for ln in block.splitlines() if ln.strip().startswith("|")]
    if len(table_lines) < 3:
        return rows
    headers = [c.strip().lower() for c in table_lines[0].strip("|").split("|")]
    for ln in table_lines[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) < 2:
            continue
        row: dict[str, str] = {}
        for i, h in enumerate(headers):
            row[h] = cells[i] if i < len(cells) else ""
        rows.append(row)
    return rows


def load_spec(root: Path) -> dict[str, Any]:
    path = root / "03_product_spec.md"
    if not path.exists():
        return {
            "exists": False,
            "must_have": [],
            "differentiators": [],
            "anti_patterns": [],
            "hypotheses": [],
            "raw": "",
        }
    raw = path.read_text(encoding="utf-8")

    def normalize(rows: list[dict[str, str]], bucket: str) -> list[dict[str, str]]:
        out = []
        for r in rows:
            vals = list(r.values())
            item_id = vals[0].strip("`") if len(vals) > 0 else ""
            title = vals[1] if len(vals) > 1 else ""
            rationale = vals[2] if len(vals) > 2 else ""
            evidence = vals[3] if len(vals) > 3 else ""
            meta = vals[4].strip("`") if len(vals) > 4 else ""
            if title.startswith("<") and title.endswith(">"):
                continue
            out.append({
                "id": item_id,
                "title": title,
                "rationale": rationale,
                "evidence": evidence,
                "meta": meta,
                "bucket": bucket,
            })
        return out

    mh = normalize(_parse_md_table(_extract_section(raw, r"1\.\s*Must-Have|Must-Have")), "must_have")
    df = normalize(_parse_md_table(_extract_section(raw, r"2\.\s*Differentiators|Differentiators")), "differentiators")
    ap = normalize(_parse_md_table(_extract_section(raw, r"3\.\s*Anti-Patterns|Anti-Patterns")), "anti_patterns")
    hyps = _extract_bullets(_extract_section(raw, r"4\.\s*Open Hypotheses|Open Hypotheses"))
    return {
        "exists": True,
        "must_have": mh,
        "differentiators": df,
        "anti_patterns": ap,
        "hypotheses": hyps,
        "raw": raw,
    }


def _ensure_spec_file(root: Path) -> Path:
    path = root / "03_product_spec.md"
    if path.exists():
        return path
    initial = f"""# 03 — Product Specification

- **Brief Reference**: `./01_brief.md`
- **Evidence Base**: `./02_references.md`
- **Last Updated**: `{today_iso()}`

---

## 1. Must-Have (Table Stakes)

| ID | Capability / Requirement | User Pain / Scenario Addressed | Verifiable Evidence (Source) | Priority |
| :--- | :--- | :--- | :--- | :--- |

---

## 2. Differentiators (Wedges & Advantages)

| ID | Differentiator | Competitor Blind Spot Exploited | Verifiable Evidence (Source) | Defensibility / Notes |
| :--- | :--- | :--- | :--- | :--- |

---

## 3. Anti-Patterns (Deliberate Avoidances)

| ID | Anti-Pattern to Avoid | Observed Failure Mode | Verifiable Evidence (Source) | Related Non-Goal |
| :--- | :--- | :--- | :--- | :--- |

---

## 4. Open Hypotheses & Next Validation Steps

- `[Hypothesis — needs validation]` Validate initial scope with early users.
"""
    path.write_text(initial, encoding="utf-8")
    return path


def add_spec_item(root: Path, bucket: str, title: str, rationale: str, evidence: str, meta: str = "P1") -> dict[str, Any]:
    path = _ensure_spec_file(root)
    spec = load_spec(root)
    bucket_map = {
        "must_have": (r"1\.\s*Must-Have|Must-Have", "MH"),
        "differentiators": (r"2\.\s*Differentiators|Differentiators", "DF"),
        "anti_patterns": (r"3\.\s*Anti-Patterns|Anti-Patterns", "AP"),
    }
    if bucket not in bucket_map:
        raise ValueError(f"Unknown bucket: {bucket}")

    heading_pat, prefix = bucket_map[bucket]
    existing = spec.get(bucket, [])
    next_num = len(existing) + 1
    item_id = f"{prefix}-{next_num:02d}"

    def esc(s: str) -> str:
        return (s or "").replace("|", "\\|").replace("\n", " ").strip()

    row_line = f"| `{item_id}` | {esc(title)} | {esc(rationale)} | {esc(evidence)} | `{esc(meta)}` |"
    raw = path.read_text(encoding="utf-8")
    raw = re.sub(r"(?m)^(-\s+\*\*Last Updated\*\*:\s*`?)[^`\n]+(`?)", rf"\g<1>{today_iso()}\g<2>", raw)

    m = re.search(rf"(?im)^##\s+{heading_pat}.*$", raw)
    if not m:
        raw = raw.rstrip() + f"\n\n{row_line}\n"
    else:
        start = m.end()
        nxt = re.search(r"(?m)^##\s+", raw[start:])
        end = start + nxt.start() if nxt else len(raw)
        section_text = raw[start:end]
        # Insert after the last table line in this section
        lines = section_text.splitlines()
        last_table_idx = -1
        for i, ln in enumerate(lines):
            if ln.strip().startswith("|"):
                last_table_idx = i
        if last_table_idx >= 0:
            lines.insert(last_table_idx + 1, row_line)
            new_section = "\n".join(lines) + ("\n" if section_text.endswith("\n") else "")
        else:
            new_section = section_text.rstrip() + "\n" + row_line + "\n"
        raw = raw[:start] + new_section + raw[end:]

    path.write_text(raw, encoding="utf-8")
    return {"id": item_id, "bucket": bucket, "title": title, "rationale": rationale, "evidence": evidence, "meta": meta}


# ---------------------------------------------------------------------------
# diffs/diff_YYYYMMDD.md parser & triage writer
# ---------------------------------------------------------------------------

def _parse_diff_file(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    items: list[dict[str, Any]] = []
    verdict_sections = [
        ("Copy", r"###\s+`?Copy`?"),
        ("Counter", r"###\s+`?Counter`?"),
        ("Ignore", r"###\s+`?Ignore`?"),
    ]
    for verdict, pat in verdict_sections:
        m = re.search(rf"(?im)^{pat}.*$", raw)
        if not m:
            continue
        start = m.end()
        nxt = re.search(r"(?m)^##[#]?\s+", raw[start:])
        block = raw[start : start + nxt.start()] if nxt else raw[start:]

        current: dict[str, Any] | None = None
        for line in block.splitlines():
            top = re.match(r"^\s*-\s+\*\*(?:\[`?([^`\]]+)`?\]\s*)?(.+?)\*\*\s*$", line)
            if top:
                if current:
                    items.append(current)
                current = {
                    "verdict": verdict,
                    "target": (top.group(1) or "").strip(),
                    "title": top.group(2).strip(),
                    "what_changed": "",
                    "evidence": "",
                    "impact": "",
                    "action": "",
                }
                continue
            if current:
                sub = re.match(r"^\s*-\s+\*\*([^*]+)\*\*:\s*(.*)$", line)
                if sub:
                    k = sub.group(1).strip().lower()
                    v = sub.group(2).strip()
                    if "what" in k or "change" in k:
                        current["what_changed"] = v
                    elif "evidence" in k or "source" in k:
                        current["evidence"] = v
                    elif "impact" in k or "why" in k:
                        current["impact"] = v
                    elif "action" in k or "recommend" in k:
                        current["action"] = v
        if current:
            items.append(current)

    win_m = re.search(r"(?im)^\s*-\s+\*\*Window Covered\*\*:\s*(.+)$", raw)
    head_m = re.search(r"(?im)^\s*-\s+\*\*Headline Takeaway\*\*:\s*(.+)$", raw)
    return {
        "filename": path.name,
        "date": re.sub(r"^diff_(\d{4})(\d{2})(\d{2})\.md$", r"\1-\2-\3", path.name),
        "window": win_m.group(1).strip() if win_m else "",
        "headline": head_m.group(1).strip() if head_m else "",
        "items": items,
        "counts": {
            "Copy": sum(1 for x in items if x["verdict"] == "Copy"),
            "Counter": sum(1 for x in items if x["verdict"] == "Counter"),
            "Ignore": sum(1 for x in items if x["verdict"] == "Ignore"),
        },
        "raw": raw,
    }


def load_diffs(root: Path) -> list[dict[str, Any]]:
    diff_dir = root / "diffs"
    if not diff_dir.exists():
        return []
    files = sorted(diff_dir.glob("diff_*.md"), reverse=True)
    return [_parse_diff_file(p) for p in files]


def record_triage_decision(root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """Record a Copy / Counter / Ignore triage decision into .alphadiff/triage_state.json,
    append to today's diffs/diff_YYYYMMDD.md, optionally promote into 03_product_spec.md,
    and update watchlist.yaml last_checked if requested."""
    verdict = payload.get("verdict", "Ignore")
    if verdict not in ("Copy", "Counter", "Ignore"):
        raise ValueError("verdict must be Copy, Counter, or Ignore")

    target = (payload.get("target") or "unknown").strip()
    title = (payload.get("title") or "").strip()
    what_changed = (payload.get("what_changed") or title).strip()
    evidence = (payload.get("evidence") or "").strip()
    impact = (payload.get("impact") or "").strip()
    action = (payload.get("action") or "").strip()
    signal_id = (payload.get("signal_id") or f"{target}:{evidence or title}").strip()

    state_dir = root / ".alphadiff"
    state_dir.mkdir(parents=True, exist_ok=True)
    triage_path = state_dir / "triage_state.json"
    triage_map: dict[str, Any] = {}
    if triage_path.exists():
        try:
            triage_map = json.loads(triage_path.read_text(encoding="utf-8"))
        except Exception:
            triage_map = {}

    decision = {
        "signal_id": signal_id,
        "verdict": verdict,
        "target": target,
        "title": title,
        "what_changed": what_changed,
        "evidence": evidence,
        "impact": impact,
        "action": action,
        "triaged_at": today_iso(),
    }
    triage_map[signal_id] = decision
    triage_path.write_text(json.dumps(triage_map, indent=2, ensure_ascii=False), encoding="utf-8")

    # Ensure today's diff report exists and append entry under matching heading
    diff_dir = root / "diffs"
    diff_dir.mkdir(parents=True, exist_ok=True)
    diff_path = diff_dir / f"diff_{today_compact()}.md"
    wl = load_watchlist(root)
    prev_checked = wl.get("last_checked") or today_iso()

    if not diff_path.exists():
        diff_path.write_text(
            f"""# Semantic Diff Report — {today_iso()}

- **Project Brief**: `../01_brief.md`
- **Watchlist**: `../watchlist.yaml`
- **Window Covered**: {prev_checked} → {today_iso()}
- **Targets Checked**: {len(wl.get("targets") or [])}

---

## 1. Executive Summary

- **Headline Takeaway**: Triaged via alphadiff Interactive Workbench.

---

## 2. Semantic Changes & Action Recommendations

### `Copy` (Adopt / Absorb)

### `Counter` (Defend / Differentiate)

### `Ignore` (Log & Skip)

---

## 3. Filtered Noise Log

- Automated noise filtering applied during signal fetch.
""",
            encoding="utf-8",
        )

    raw = diff_path.read_text(encoding="utf-8")
    impact_label = "Why Ignore" if verdict == "Ignore" else "Impact on Us"
    entry_lines = [
        f"- **[{target}] {title}**",
        f"  - **What Changed**: {what_changed}",
        f"  - **Evidence**: {evidence or 'N/A'}",
        f"  - **{impact_label}**: {impact or 'Triaged from workbench'}",
    ]
    if verdict != "Ignore":
        entry_lines.append(f"  - **Recommended Action**: {action or 'Follow up in sprint'}")
    entry_block = "\n".join(entry_lines) + "\n"

    pat = rf"(?im)^###\s+`?{re.escape(verdict)}`?.*$"
    m = re.search(pat, raw)
    if m and (evidence not in raw or not evidence):
        insert_pos = m.end()
        raw = raw[:insert_pos] + "\n" + entry_block + raw[insert_pos:]
        diff_path.write_text(raw, encoding="utf-8")

    promoted = None
    if payload.get("promote_to_spec"):
        bucket = payload.get("spec_bucket") or (
            "must_have" if verdict == "Copy" else ("differentiators" if verdict == "Counter" else "anti_patterns")
        )
        promoted = add_spec_item(
            root,
            bucket=bucket,
            title=title,
            rationale=impact or what_changed,
            evidence=evidence or target,
            meta=verdict,
        )

    if payload.get("advance_cursor", False):
        wl["last_checked"] = today_iso()
        for t in wl.get("targets") or []:
            if t.get("name") == target or target == "all":
                t["last_checked"] = today_iso()
        save_watchlist(root, wl)

    return {
        "decision": decision,
        "diff_file": str(diff_path.relative_to(root)).replace("\\", "/"),
        "promoted": promoted,
    }


def load_signals(root: Path) -> dict[str, Any]:
    path = root / ".alphadiff" / "latest_signals.json"
    if not path.exists():
        return {"exists": False, "fetched_at": "", "targets": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["exists"] = True
        return data
    except Exception:
        return {"exists": False, "fetched_at": "", "targets": []}


def load_triage_state(root: Path) -> dict[str, Any]:
    path = root / ".alphadiff" / "triage_state.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def load_project_state(root: Path) -> dict[str, Any]:
    root = root.resolve()
    ref_path = root / "02_references.md"
    return {
        "project_root": str(root),
        "project_name": root.name,
        "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "brief": load_brief(root),
        "watchlist": load_watchlist(root),
        "references": {
            "exists": ref_path.exists(),
            "raw": ref_path.read_text(encoding="utf-8") if ref_path.exists() else "",
        },
        "spec": load_spec(root),
        "diffs": load_diffs(root),
        "signals": load_signals(root),
        "triage": load_triage_state(root),
    }
