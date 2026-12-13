#!/usr/bin/env python3
"""Render an offline decision brief from agent-authored JSON or a signal snapshot."""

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

from evidence import audit_report  # noqa: E402
from state_parser import load_project_state, today_iso  # noqa: E402

TEMPLATE_PATH = SKILL_ROOT / "templates" / "report_app.html"
PLACEHOLDER = "/*__EMBEDDED_REPORT__*/ {}"


def _fallback_report_from_state(state: dict[str, Any]) -> dict[str, Any]:
    """Build a clean baseline report JSON automatically when `.alphadiff/report_data.json` is absent."""
    proj = state["signals"].get("project") or state.get("project_name") or "Project"
    brief = state.get("brief") or {}
    signals = state.get("signals") or {}
    targets = signals.get("targets") or []
    spec = state.get("spec") or {}
    diffs = state.get("diffs") or []
    local_proj = signals.get("local_project") or {}

    forges = sorted({t.get("platform", "github") for t in targets})

    # Build Stack X-Ray cards from real extracted manifests
    stack_xray: list[dict[str, Any]] = []
    if local_proj:
        local_deps = [d for deps in (local_proj.get("manifests") or {}).values() for d in deps][:12]
        stack_xray.append({
            "name": proj,
            "is_ours": True,
            "language": "",
            "summary": brief.get("positioning") or "Local repository baseline scanned directly from workspace.",
            "stack": local_deps,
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
                quote = quote[:260].rstrip()
            voc.append({
                "target": t.get("name") or t.get("repo"),
                "platform": t.get("platform", "github"),
                "theme": f"Issue #{iss.get('number')}",
                "upvotes": iss.get("upvotes", 0),
                "comments": iss.get("comments", 0),
                "quote": quote,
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
                    "priority": item.get("meta") if bucket == "must_have" else "",
                    "title": item.get("title", ""),
                    "competitor_move": item.get("rationale", ""),
                    "our_gap": "Baseline extracted from 03_product_spec.md",
                    "plan": item.get("title", ""),
                    "url": item.get("evidence", "") if str(item.get("evidence", "")).startswith("http") else "",
                })

    noise = [
        f"{t.get('repo')} · {t.get('noise_commits_filtered', 0)} commits filtered, {len(t.get('commits') or [])} retained."
        for t in targets
    ]

    changes = [t["changes"] for t in targets if t.get("changes", {}).get("status") == "compared"]
    first_seen = sum(len(c["first_seen"]) for c in changes)
    updated = sum(len(c["updated_issues"]) for c in changes)
    summary = (f"Across {len(changes)} previously scanned repositories, {first_seen} items appeared "
               f"for the first time in this sample and {updated} issues changed."
               if changes else "First snapshot. Run the collector again to see changes.")
    return {
        "meta": {
            "project": proj,
            "mode": "Baseline Snapshot",
            "date": signals.get("date") or today_iso(),
            "window": "",
            "forges": forges,
            "title": {"en": f"{proj} — Competitive Intelligence Brief", "zh": f"{proj} — 竞品深度情报简报"},
            "subtitle": brief.get("positioning") or summary,
        },
        "executive_verdict": {
            "headline": {"en": f"Snapshot of {len(targets)} repositories. Ask your agent to compare these signals with your project and write .alphadiff/report_data.json.",
                         "zh": f"已整理 {len(targets)} 个仓库的快照。请让助手结合本地项目做判断，写入 .alphadiff/report_data.json。"},
            "opportunity": "",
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


def read_object(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def load_report_payload(project_root: Path, *, demo=False, strict=False) -> dict[str, Any]:
    folder = SKILL_ROOT / "examples" if demo else project_root / ".alphadiff"
    report_json = folder / "report_data.json"
    snapshot = folder / "latest_signals.json"
    signals = read_object(snapshot) if snapshot.exists() else {}
    if report_json.exists():
        report = read_object(report_json)
    elif strict or demo:
        raise ValueError(f"Missing {report_json}. Ask your agent to write the decision brief first.")
    else:
        state = load_project_state(project_root)
        if not (signals.get("targets") or state["diffs"] or state["spec"].get("exists")):
            raise ValueError("No signals or brief yet. Run with --demo or configure watchlist.yaml and run fetch_signals.py.")
        report = _fallback_report_from_state(state)

    errors = audit_report(report, signals)
    if errors:
        message = "\n".join(errors)
        if strict:
            raise ValueError(message)
        print(f"[alphadiff] Review before sharing:\n{message}", file=sys.stderr)
    return report


def build_report_html(project_root: Path, output_name: str = "alphadiff-report.html",
                      *, demo=False, strict=False) -> Path:
    payload = load_report_payload(project_root, demo=demo, strict=strict)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    safe_json = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"Placeholder {PLACEHOLDER!r} missing in {TEMPLATE_PATH}")
    html = template.replace(PLACEHOLDER, safe_json, 1)
    out_path = project_root / output_name
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".", help="Project directory")
    parser.add_argument("--out", help="Output file relative to the project")
    parser.add_argument("--demo", action="store_true", help="Use the bundled offline example")
    parser.add_argument("--strict", action="store_true", help="Require authored data and matching citations")
    parser.add_argument("--open", action="store_true", help="Open the generated report in your browser")
    args = parser.parse_args()
    project_root = Path(args.project).resolve()
    output = args.out or ("alphadiff-demo.html" if args.demo else "alphadiff-report.html")
    try:
        out_path = build_report_html(project_root, output, demo=args.demo, strict=args.strict)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"[alphadiff] Built {out_path}")
    if args.open:
        webbrowser.open(out_path.as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
