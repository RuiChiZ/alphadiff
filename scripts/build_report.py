#!/usr/bin/env python3
"""Build product discovery reports, prior decision reviews or legacy reports."""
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

import discover
import research
import link_issue
import brief
from issue import compile_issue
from render_issue import render as render_issue
from inspiration import compile_story
from render_inspiration import render as render_inspiration
from history import atomic_write, read_latest, valid_run_id
from render_review import render
from report_theme import detect_brand
from review import compile_review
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


def build_report_html(project_root: Path, output_name: str = "alphadiff-report.html",
                      review_path=None, lang="en", legacy=False, run_id=None, theme="optiver",
                      ideas_path=None, mode="auto", issue_path=None, fieldwork_path=None,
                      connection=None, priors=(), sample_sources=None, strategy_path=None, brief_path=None) -> Path:
    if theme not in ("optiver", "auto") or (legacy and theme == "auto"):
        raise ValueError("Use optiver or auto. Legacy has its own theme.")
    if mode not in ("auto", "strategy", "fieldwork", "research", "discover", "review"):
        raise ValueError("Unknown report mode")
    drafts = [key for key, file in (("review", review_path), ("discover", ideas_path),
                                   ("research", issue_path)) if file]
    if strategy_path or brief_path:
        if (not strategy_path or not brief_path or any((legacy, drafts, run_id, fieldwork_path, connection,
                                                       sample_sources)) or mode not in ("strategy", "auto")):
            raise ValueError("Publish using --strategy DIR and --brief FILE together")
        return brief.publish(project_root, strategy_path, brief_path, project_root / output_name, lang, theme, priors)
    if fieldwork_path or connection or priors or sample_sources:
        if (not fieldwork_path or not connection or legacy or drafts or run_id
                or mode not in ("auto", "fieldwork")):
            raise ValueError("Publish using --fieldwork DIR and --connection FILE together")
        return link_issue.publish(project_root, fieldwork_path, connection, project_root / output_name,
                                  theme, priors, sample_sources)
    if len(drafts) > 1 or (drafts and mode not in ("auto", drafts[0])):
        raise ValueError("Use one draft with a compatible report mode")
    if run_id and (drafts or not valid_run_id(run_id)):
        raise ValueError("--run is for replaying an archived run without a new draft")
    if not legacy:
        if mode == "auto" and not drafts:
            if run_id:
                if (brief.folder(project_root) / "runs" / (run_id + ".json")).exists():
                    mode = "strategy"
                elif (link_issue.folder(project_root) / "runs" / (run_id + ".json")).exists():
                    mode = "fieldwork"
            elif brief.latest_id(project_root):
                mode = "strategy"
            elif link_issue.latest_id(project_root):
                mode = "fieldwork"
        if mode == "strategy":
            return brief.replay(project_root, run_id, project_root / output_name, theme)
        if mode == "fieldwork":
            return link_issue.replay(project_root, run_id, project_root / output_name, theme)
        if drafts:
            mode = drafts[0]
        elif mode == "auto":
            if run_id:
                mode = next((name for name, base in (("research", research.folder(project_root)),
                                                      ("discover", discover.folder(project_root)))
                             if (base / "runs" / (run_id + ".json")).exists()), "review")
            else:
                pointer = discover.folder(project_root) / "latest"
                stamps = {"review": read_latest(project_root).get("run_id", ""),
                          "discover": pointer.read_text(encoding="utf-8").strip() if pointer.exists() else "",
                          "research": research.latest_id(project_root) or ""}
                mode = max(stamps, key=stamps.get)
        if mode == "research":
            snapshot = research.load(project_root, run_id)
            report = compile_issue(project_root, snapshot, issue_path)
            renderer = render_issue
        elif mode == "discover":
            snapshot = discover.load(project_root, run_id)
            if not snapshot:
                raise ValueError("Run discover.py before submitting ideas")
            report = compile_story(project_root, snapshot, ideas_path)
            renderer = render_inspiration
        else:
            if run_id:
                path = project_root / ".alphadiff/runs" / (run_id + ".json")
                snapshot = json.loads(path.read_text(encoding="utf-8"))
                if snapshot["run_id"] != run_id:
                    raise ValueError("Mismatched run id in archive")
            else:
                snapshot = read_latest(project_root)
            if not snapshot:
                raise ValueError("Run research.py first, or select an existing archived run")
            report = compile_review(project_root, snapshot, review_path)
            renderer = render
        brand = detect_brand(project_root)
        if theme == "auto":
            message = f"repo {brand.color} ({brand.source})" if brand else "fallback to optiver"
            print(f"[alphadiff] Theme: {message}", file=sys.stderr)
        html = renderer(snapshot, report, lang, brand, theme)
        out_path = project_root / output_name
        atomic_write(out_path, html)
        return out_path
    if drafts or run_id or mode != "auto":
        raise ValueError("Do not combine --legacy with other drafts or modes")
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
    parser = argparse.ArgumentParser(description="Build a product discovery issue or decision review.")
    parser.add_argument("--project", default=".", help="Target project directory (e.g., flagship/)")
    parser.add_argument("--out", default="alphadiff-report.html", help="Output HTML filename")
    parser.add_argument("--open", action="store_true", help="Automatically open the generated report in default browser")
    parser.add_argument("--mode", choices=["auto", "strategy", "fieldwork", "research", "discover", "review"], default="auto",
                        help="Replay the most recent v0.8 product brief when available")
    parser.add_argument("--strategy", type=Path, help="v0.8 directory created by strategy.py")
    parser.add_argument("--brief", type=Path, help="Product-led brief for the current shortlist")
    parser.add_argument("--fieldwork", type=Path, help="External directory containing sealed.json")
    parser.add_argument("--connection", type=Path, help="Product-only profile and project addendum")
    parser.add_argument("--sample-sources", type=Path, help="Optional public evidence collected after sealing")
    parser.add_argument("--prior", type=Path, action="append", default=[],
                        help="Extra prior HTML/JSON export for deduplication only (repeatable)")
    parser.add_argument("--issue", type=Path, help="v0.6 editorial draft for the current research run")
    parser.add_argument("--ideas", type=Path, help="Product ideas for the current discovery run")
    parser.add_argument("--review", type=Path, help="Agent or human review JSON for this run")
    parser.add_argument("--lang", choices=("en", "zh"), default="en")
    parser.add_argument("--theme", choices=("optiver", "auto"), default="optiver",
                        help="Start in blue/white (default) or follow the project accent with blue fallback")
    parser.add_argument("--run", help="Render an archived run and its saved decisions")
    parser.add_argument("--legacy", action="store_true", help="Render v0.3 report_data.json")
    args = parser.parse_args()

    project_root = Path(args.project).resolve()
    try:
        out_path = build_report_html(project_root, args.out, args.review, args.lang, args.legacy, args.run, args.theme,
                                     ideas_path=args.ideas, mode=args.mode, issue_path=args.issue,
                                     fieldwork_path=args.fieldwork, connection=args.connection, priors=args.prior,
                                     sample_sources=args.sample_sources, strategy_path=args.strategy,
                                     brief_path=args.brief)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"[alphadiff] Built report: {out_path}")
    if args.open:
        try:
            webbrowser.open(out_path.as_uri())
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
