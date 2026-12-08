#!/usr/bin/env python3
"""Compile PM-grade, editorial-style single-file HTML intelligence report (`alphadiff-report.html`).

Zero third-party dependencies (Python 3 stdlib only).
Reads `.alphadiff/report_data.json` (synthesized by the AI agent under the Anti-Fluff Contract),
or automatically synthesizes a clean baseline report from `.alphadiff/latest_signals.json` +
Markdown files if `report_data.json` has not been authored yet.

Usage:
  python scripts/build_report.py --project /path/to/flagship
  python scripts/build_report.py --project . --out alphadiff-report.html --open
"""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from state_parser import load_project_state, today_iso  # noqa: E402

TEMPLATE_PATH = SKILL_ROOT / "templates" / "report_app.html"
PLACEHOLDER = "/*__EMBEDDED_REPORT__*/ {}"


def _fallback_report_from_state(state: dict[str, Any]) -> dict[str, Any]:
    """Build a clean baseline report JSON automatically when `.alphadiff/report_data.json` is absent."""
    proj = state.get("project_name") or "Project"
    brief = state.get("brief") or {}
    signals = state.get("signals") or {}
    targets = signals.get("targets") or []
    spec = state.get("spec") or {}
    diffs = state.get("diffs") or []
    local_proj = signals.get("local_project") or {}

    forges = sorted({t.get("platform", "github") for t in targets}) or ["github"]

    # Build Stack X-Ray cards from real extracted manifests
    stack_xray: list[dict[str, Any]] = []
    if local_proj:
        local_deps = [d for deps in (local_proj.get("manifests") or {}).values() for d in deps][:12]
        stack_xray.append({
            "name": proj,
            "is_ours": True,
            "language": "",
            "summary": brief.get("positioning") or "Local repository baseline scanned directly from workspace.",
            "stack": local_deps or [e["name"] for e in (local_proj.get("top_level_tree") or [])[:8]],
            "recent_bet": "",
            "tradeoff": "",
        })

    for t in targets:
        meta = t.get("meta") or {}
        deps = [d for dl in (t.get("tech_stack") or {}).values() for d in dl][:12]
        latest_rel = (t.get("releases") or [{}])[0]
        latest_commit = (t.get("commits") or [{}])[0]
        stack_xray.append({
            "name": t.get("name") or t.get("repo"),
            "repo": t.get("repo"),
            "platform": t.get("platform", "github"),
            "url": t.get("url", ""),
            "language": meta.get("language", ""),
            "license": meta.get("license", ""),
            "stars": meta.get("stars", ""),
            "summary": meta.get("description") or "",
            "stack": deps,
            "recent_bet": latest_rel.get("name") or latest_commit.get("message") or "",
            "tradeoff": f"{len(t.get('issues') or [])} active open issues extracted.",
        })

    # Build Voice of Customer cards from top open issues with body excerpts
    voc: list[dict[str, Any]] = []
    for t in targets:
        for iss in (t.get("issues") or [])[:2]:
            quote = iss.get("body_excerpt") or iss.get("title") or ""
            if len(quote) > 260:
                quote = quote[:257].rstrip() + "..."
            voc.append({
                "target": t.get("name") or t.get("repo"),
                "platform": t.get("platform", "github"),
                "theme": f"Issue #{iss.get('number')}",
                "upvotes": iss.get("upvotes", 0),
                "comments": iss.get("comments", 0),
                "quote": f"{iss.get('title')}: {quote}" if quote and quote != iss.get("title") else iss.get("title", ""),
                "implication": "Review this pain point against our 01_brief.md scope and Non-Goals.",
                "cite_label": f"{t.get('name')} #{iss.get('number')}",
                "url": iss.get("url", ""),
            })

    # Build Decisions from latest diff or 03_product_spec.md
    decisions: list[dict[str, Any]] = []
    if diffs:
        for idx, it in enumerate(diffs[0].get("items") or [], 1):
            v = "Avoid" if it.get("verdict") == "Ignore" else it.get("verdict", "Copy")
            decisions.append({
                "id": f"D-{idx:02d}",
                "verdict": v,
                "priority": "P1",
                "effort": "M",
                "title": it.get("title", ""),
                "competitor_move": it.get("what_changed", ""),
                "our_gap": it.get("impact", ""),
                "plan": it.get("action", ""),
                "url": it.get("evidence", ""),
                "source_repo": it.get("target", ""),
            })
    else:
        for bucket, verdict in (("must_have", "Copy"), ("differentiators", "Counter"), ("anti_patterns", "Avoid")):
            for item in spec.get(bucket) or []:
                decisions.append({
                    "id": item.get("id", ""),
                    "verdict": verdict,
                    "priority": item.get("meta") or "P1",
                    "effort": "M",
                    "title": item.get("title", ""),
                    "competitor_move": item.get("rationale", ""),
                    "our_gap": "Baseline extracted from 03_product_spec.md",
                    "plan": item.get("title", ""),
                    "url": item.get("evidence", "") if str(item.get("evidence", "")).startswith("http") else "",
                })

    noise = [
        f"{t.get('repo')}: {t.get('noise_commits_filtered', 0)} noise commits filtered; {len(t.get('commits') or [])} signal commits retained."
        for t in targets
    ]

    return {
        "meta": {
            "project": proj,
            "mode": "Baseline Snapshot",
            "date": today_iso(),
            "window": signals.get("default_since", ""),
            "forges": forges,
            "title": {"en": f"{proj} — Competitive Intelligence Brief", "zh": f"{proj} — 竞品深度情报简报"},
            "subtitle": brief.get("positioning") or "Auto-assembled from latest GitHub & Gitee X-Ray signals.",
        },
        "executive_verdict": {
            "headline": brief.get("positioning") or f"Deep X-Ray captured {len(targets)} targets for {proj}. Ask your agent to synthesize `.alphadiff/report_data.json` for a full head-to-head PM verdict.",
            "opportunity": "Inspect Voice of Customer pain points below for wedge opportunities.",
            "threat": "Review competitor 90-day releases and dependency shifts below.",
            "trap": (brief.get("non_goals") or ["Avoid building features excluded by Non-Goals."])[0],
        },
        "capability_matrix": {
            "competitors": [{"name": t.get("name"), "platform": t.get("platform"), "stars": (t.get("meta") or {}).get("stars", "")} for t in targets],
            "rows": [],
        },
        "voice_of_customer": voc[:8],
        "stack_xray": stack_xray,
        "decisions": decisions,
        "appendix": {"noise_filtered": noise, "raw_sources": []},
    }


def load_report_payload(project_root: Path) -> dict[str, Any]:
    report_json = project_root / ".alphadiff" / "report_data.json"
    if report_json.exists():
        try:
            return json.loads(report_json.read_text(encoding="utf-8"))
        except Exception as e:
            sys.stderr.write(f"[alphadiff] Warning: failed to parse {report_json}: {e}\n")
    state = load_project_state(project_root)
    return _fallback_report_from_state(state)


def build_report_html(project_root: Path, output_name: str = "alphadiff-report.html") -> Path:
    payload = load_report_payload(project_root)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    safe_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"Placeholder {PLACEHOLDER!r} missing in {TEMPLATE_PATH}")
    html = template.replace(PLACEHOLDER, safe_json, 1)
    out_path = project_root / output_name
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build editorial-grade single-file alphadiff HTML report.")
    parser.add_argument("--project", default=".", help="Target project directory (e.g., flagship/)")
    parser.add_argument("--out", default="alphadiff-report.html", help="Output HTML filename")
    parser.add_argument("--open", action="store_true", help="Automatically open the generated report in default browser")
    args = parser.parse_args()

    project_root = Path(args.project).resolve()
    out_path = build_report_html(project_root, args.out)
    print(f"[alphadiff] Built editorial report: {out_path}")
    if args.open:
        try:
            webbrowser.open(out_path.as_uri())
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
