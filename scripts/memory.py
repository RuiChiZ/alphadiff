#!/usr/bin/env python3
"""Record confirmed decisions and append observed outcomes in the current project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

if __package__:
    from .decision_memory import add_decision, get_decision, list_decisions, render_memory, review_decision
else:
    from decision_memory import add_decision, get_decision, list_decisions, render_memory, review_decision


def adopt(root: Path, key: str, review_on: str, lang: str) -> dict:
    """Freeze an explicitly accepted experiment before the next report replaces it."""
    if __package__:
        from .build_report import load_report_payload
    else:
        from build_report import load_report_payload

    report = load_report_payload(root, strict=True)
    if report.get("focus", {}).get("decision_id") != key:
        raise ValueError("Choose the current focus.decision_id, or use add for a separate decision")
    item = next(d for d in report["decisions"] if d["id"] == key)

    def pick(value):
        if isinstance(value, dict):
            return value.get(lang) or value.get("en") or value.get("zh")
        return value

    return add_decision(root, {
        "question": pick(report["meta"]["title"]),
        "decision": f"{pick(item['title'])} · {pick(item['timebox'])}\n{pick(item['plan'])}",
        "why": f"{pick(item['our_gap'])}\n{pick(item['competitor_move'])}",
        "expected": pick(item["success"]),
        "revisit": pick(item["stop"]),
        "source": f"{key} · {pick(item['local_path'])}\n{item['url']}",
        "review_on": review_on,
    })


def describe(record: dict) -> str:
    lines = [f"# {record['id']} · {record['question']}", "",
             f"{record['date']} · {record['status']}"]
    for field, title in (("decision", "Decision"), ("why", "Why"), ("expected", "Expected benefit"),
                         ("revisit", "Reconsider when"), ("source", "Source"),
                         ("review_on", "Original review date")):
        if record[field]:
            lines += ["", f"## {title}", "", record[field]]
    for review in record["reviews"]:
        lines += ["", f"## {review['date']} · {review['status']}", "", review["outcome"]]
        if review["effort"]:
            lines += ["", f"Effort · {review['effort']}"]
        if review["next_review"]:
            lines += ["", f"Next review · {review['next_review']}"]
    if not record["reviews"]:
        lines += ["", "No outcome recorded yet."]
    if record["due"]:
        lines += ["", f"**Review due · {record['next_review']}**"]
    return "\n".join(lines)


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--project", type=Path, help="Project directory (default: current directory)")
    common.add_argument("--json", action="store_true", help="Print machine-readable output")
    cli = argparse.ArgumentParser(description=__doc__, parents=[common])
    commands = cli.add_subparsers(dest="action", required=True)
    add = commands.add_parser("add", parents=[common], help="Save a confirmed choice")
    add.add_argument("--question", required=True)
    add.add_argument("--decision", required=True)
    add.add_argument("--why", required=True)
    add.add_argument("--expected", required=True, help="Expected benefit or success criterion")
    add.add_argument("--revisit", required=True, help="What would make us reconsider?")
    add.add_argument("--review-on", required=True, metavar="YYYY-MM-DD")
    add.add_argument("--source", help="Optional evidence, local path or URL")
    add.add_argument("--date", help="Original decision date (default: today)")

    accept = commands.add_parser("adopt", parents=[common], help="Accept a cited experiment from the current brief")
    accept.add_argument("id", help="The report's focus.decision_id")
    accept.add_argument("--review-on", required=True, metavar="YYYY-MM-DD")
    accept.add_argument("--lang", choices=("zh", "en"), default="en")

    listing = commands.add_parser("list", parents=[common], help="Find decisions, earliest review first")
    listing.add_argument("--search", default="", help="Search decisions, reasons and outcomes")
    listing.add_argument("--due", action="store_true", help="Only open decisions due for review")
    listing.add_argument("--as-of", metavar="YYYY-MM-DD", help="Date for computing due flags")
    show = commands.add_parser("show", parents=[common], help="Print the original decision and review history")
    show.add_argument("id")

    export = commands.add_parser("export", parents=[common], help="Make a private read-only HTML snapshot")
    export.add_argument("--lang", choices=("zh", "en"), help="Initial interface language")
    check = commands.add_parser("review", parents=[common], help="Append an outcome without changing the original")
    check.add_argument("id")
    check.add_argument("--status", choices=("continue", "adjust", "complete", "stop"), required=True)
    check.add_argument("--outcome", required=True, help="Observed result and what changes next")
    check.add_argument("--effort", help="Actual effort, e.g. 90 minutes")
    check.add_argument("--next-review", metavar="YYYY-MM-DD", help="Required for continue and adjust")
    check.add_argument("--date", help="Review date (default: today)")
    return cli


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    root = getattr(args, "project", Path.cwd()).resolve()
    fields = {key: val for key, val in vars(args).items() if val is not None}
    try:
        if args.action == "export":
            html = render_memory(root, lang=args.lang)
            output = root / ".alphadiff" / "decisions" / "index.html"
            if not output.parent.is_dir():
                cli.error("No decisions to export yet")
            if output.is_symlink():
                cli.error("Refusing to write a symlink")
            output.write_text(html, encoding="utf-8")
            print(json.dumps({"output": str(output)}) if getattr(args, "json", False) else output)
            return 0
        if args.action == "add":
            result = add_decision(root, fields)
        elif args.action == "adopt":
            result = adopt(root, args.id, args.review_on, args.lang)
        elif args.action == "review":
            result = review_decision(root, args.id, fields)
        elif args.action == "show":
            result = get_decision(root, args.id)
        else:
            result = list_decisions(root, as_of=args.as_of, due_only=args.due, search=args.search)
    except (ValueError, OSError) as exc:
        cli.error(str(exc))
    if getattr(args, "json", False):
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif isinstance(result, list):
        for row in result:
            when = row["next_review"] or "closed"
            label = "DUE" if row["due"] else row["status"]
            print(f"{row['id']}  {when}  {label}  {row['question']}")
        if not result:
            print("No reviews due." if args.due else "No matching decisions.")
    else:
        print(describe(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
