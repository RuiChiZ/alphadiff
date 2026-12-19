#!/usr/bin/env python3
"""Collect and seal a standalone issue in a fresh directory. No project argument or project history."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

if __package__:
    from . import research
    from .history import atomic_write, digest, valid_run_id
    from .issue import check_issue
    from .recount import recount
    from .render_issue import render
else:
    import research
    from history import atomic_write, digest, valid_run_id
    from issue import check_issue
    from recount import recount
    from render_issue import render


def read(path):
    if path.is_symlink():
        raise ValueError("Use regular files in the research directory")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def dump(data):
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def collect(work, plan, get=research.fetch):
    products, sources = research.prepare(plan, external=True)
    if work.is_symlink() or (work.exists() and any(work.iterdir())):
        raise ValueError("Start each collection in a fresh directory")
    work.mkdir(parents=True, exist_ok=True)
    lock = work / "collecting.lock"
    lock.touch(exist_ok=False)
    try:
        if (work / "sources.json").exists():
            raise ValueError("Another collection finished first. Use a fresh directory")
        research.read_documents(sources, plan.get("terms", []), {}, get)
        now = dt.datetime.now(dt.timezone.utc)
        snapshot = {"schema_version": "0.7", "run_id": now.strftime("%Y%m%dT%H%M%S%fZ"),
                    "date": now.date().isoformat(), "products": products, "sources": sources}
        atomic_write(work / "sources.json", dump(snapshot))
        return snapshot
    finally:
        lock.unlink()


def check_fields(raw, parsed):
    """Reject unrecognized context even in nested objects that would otherwise be archived."""
    if isinstance(raw, dict):
        if set(raw) - set(parsed):
            raise ValueError("Unexpected field in the issue")
        for key, value in raw.items():
            check_fields(value, parsed[key])
    elif isinstance(raw, list):
        for value, accepted in zip(raw, parsed):
            check_fields(value, accepted)


def check_snapshot(snapshot):
    if (not isinstance(snapshot, dict) or snapshot.get("schema_version") != "0.7"
            or not valid_run_id(snapshot.get("run_id"))
            or not isinstance(snapshot.get("products"), dict) or not isinstance(snapshot.get("sources"), dict)
            or set(snapshot) != {"schema_version", "run_id", "date", "products", "sources"}):
        raise ValueError("Invalid external snapshot")


def validate(snapshot, draft):
    check_snapshot(snapshot)
    issue = check_issue(snapshot, draft, external=True)
    if issue["cover"] is None:
        cover = draft["cover"]
        issue["cover"] = recount(snapshot, issue["cases"][0]["product"], cover)
        check_fields(cover, {"prompt": "", "note": "", "options": issue["cover"]["options"],
                             "recount": cover["recount"]})
        draft = dict(draft, cover=None)
    check_fields(draft, issue)
    return issue


def seal(work, draft, lang):
    if lang not in ("en", "zh"):
        raise ValueError("Use en or zh")
    snapshot = read(work / "sources.json")
    issue = validate(snapshot, draft)
    html = render(snapshot, issue, lang)
    packet = {"snapshot": snapshot, "draft": draft, "language": lang,
              "sealed_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    packet["fingerprint"] = digest(packet)
    dest = work / "sealed.json"
    lock = work / "sealing.lock"
    lock.touch(exist_ok=False)
    try:
        if dest.exists():
            raise ValueError("Already sealed. Start a fresh workspace for a new question.")
        atomic_write(work / "outside.html", html)
        atomic_write(dest, dump(packet))
    finally:
        lock.unlink()
    return packet


def open_packet(packet):
    """Verify the original material on each publish and replay, including tabular calculations."""
    data = {k: v for k, v in packet.items() if k != "fingerprint"}
    if (set(data) != {"snapshot", "draft", "language", "sealed_at"}
            or data["language"] not in ("zh", "en") or digest(data) != packet.get("fingerprint")):
        raise ValueError("The sealed research has changed")
    return data["snapshot"], validate(data["snapshot"], data["draft"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("collect", "read", "seal"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--work", required=True, type=Path)
        if name == "collect":
            cmd.add_argument("--plan", required=True, type=Path)
        if name == "read":
            cmd.add_argument("--source", required=True)
        if name == "seal":
            cmd.add_argument("--draft", required=True, type=Path)
            cmd.add_argument("--lang", choices=("en", "zh"), default="en")
    args = parser.parse_args()
    try:
        if args.action == "collect":
            run = collect(args.work, read(args.plan))
            print(run["run_id"])
            for key, doc in run["sources"].items():
                print(key, doc.get("error", doc["kind"]), "truncated" if doc.get("truncated") else "")
                for lead in doc.get("leads", []):
                    print("  ↳", lead["title"], lead["url"])
            return int(any("error" in d for d in run["sources"].values()))
        if args.action == "read":
            source = read(args.work / "sources.json")["sources"].get(args.source, {})
            if not source.get("text"):
                raise ValueError("No readable text for that source")
            print(source["text"])
        if args.action == "seal":
            packet = seal(args.work, read(args.draft), args.lang)
            print(args.work / "outside.html", packet["fingerprint"])
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
