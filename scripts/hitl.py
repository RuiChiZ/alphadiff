#!/usr/bin/env python3
"""AlphaDiff 0.9. Each proposal waits for a revision-specific human response."""
from __future__ import annotations

import argparse
from pathlib import Path
import uuid

if __package__:
    from . import dialogue, github_first, novelty, research, render_hitl
    from .fieldwork import read, dump
    from .history import atomic_write, digest
    from .product_context import fields
    from .report_theme import detect_brand
else:
    import dialogue, github_first, novelty, research, render_hitl
    from fieldwork import read, dump
    from history import atomic_write, digest
    from product_context import fields
    from report_theme import detect_brand

ROUNDS = ("product", "map", "study", "options")
ROWS = {"product": ("flows", "positions"), "map": ("directions",),
        "study": ("cases",), "options": ("opportunities",)}
MARKS = {"flows": ("primary", "secondary", "skip", "correct"),
         "positions": ("primary", "secondary", "open", "correct"),
         "directions": ("focus", "skip", "correct"),
         "cases": ("focus", "skip", "deepen", "correct"),
         "opportunities": ("accept", "save", "reject", "deepen", "correct")}


def initial(memory=None):
    return dict(version="0.9", cycle=uuid.uuid4().hex, stage="product", pending=None,
                memory=memory, serial=0, reviews={}, revisions=[])


def load(base):
    file = base / "session.json"
    if file.is_symlink():
        raise ValueError("Use a local session")
    if not file.exists():
        return initial()
    state = read(file)
    fingerprint = state.pop("fingerprint", None)
    if state.get("version") != "0.9" or digest(state) != fingerprint:
        raise ValueError("Changed review state. Restore the local session")
    return state


def scope(state):
    memory = state["memory"]
    return {**dialogue.profile(memory["product"]), "areas": {
        f["id"]: f["title"] for f in memory["product"]["flows"]
        if memory["marks"].get(f["id"]) != "skip"}}


def present(state, stage, data, root, *, overview=None, lang="zh", priors=()):
    if stage == "product":
        page = dialogue.product(data, root, overview)
        old = state["memory"]
        if old and old["product"]["name"] != page["name"]:
            raise ValueError("Keep separate product archives")
        state["lang"] = lang
    elif stage == "map":
        if "search" not in state:
            raise ValueError("Search after the product review first")
        page = dialogue.directions(data, state)
        if any(d["flow"] not in scope(state)["areas"] for d in page["directions"]):
            raise ValueError("Excluded task")
    elif stage == "study":
        if "snapshot" not in state:
            raise ValueError("Collect the approved projects first")
        page = dialogue.study(data, state)
        novelty.check(root, page, priors)
    else:
        page = dialogue.options(data, state)
        novelty.check(root, page, priors)
    state["serial"] += 1
    revision = f'{stage}-{state["serial"]}-' + digest([state["cycle"], page])[:10]
    state["pending"] = dict(page=page, revision=revision)


def review_ids(stage, page):
    return {item.get("id", item.get("product")): group
            for group in ROWS[stage] for item in page[group]}


def respond(state, reply):
    pending = state["pending"]
    stage = state["stage"]
    if not pending or reply.get("revision") != pending["revision"]:
        raise ValueError("Respond only to the current pending revision")
    if set(reply) - {"revision", "action", "marks", "comment", "notes"}:
        raise ValueError("Unknown response fields")
    action = reply.get("action")
    marks, notes = reply.get("marks", {}), reply.get("notes", {})
    if action not in ("approve", "revise") or not isinstance(marks, dict) or not isinstance(notes, dict):
        raise ValueError("Explicit approve or revise required")
    ids = review_ids(stage, pending["page"])
    if (any(k not in ids or v not in MARKS[ids[k]] for k, v in marks.items())
            or set(notes) - set(ids)):
        raise ValueError("Review marks must match this document")
    comment = "" if reply.get("comment", "") == "" else fields(reply, comment=1400)["comment"]
    notes = {k: fields(notes, **{k: 500})[k] for k in notes}
    if action == "revise" and not (comment or notes or "deepen" in marks.values()):
        raise ValueError("Include the requested changes")
    if action == "approve":
        if {"correct", "deepen"}.intersection(marks.values()):
            raise ValueError("Resolve requested corrections or further research before approval")
        if stage in ("product", "map") and all(marks.get(k) == "skip"
                                               for k in ids if ids[k] != "positions"):
            raise ValueError("Revise an empty scope before proceeding")
    pending.update(marks=marks, comment=comment, notes=notes)
    state["pending"] = None
    if action == "revise":
        state["revisions"].append(dict(stage=stage, **pending))
        if stage == "options" and "deepen" in marks.values():
            state["stage"] = "study"
            state["reviews"].pop("study")
        return
    state["reviews"][stage] = pending
    if stage == "product":
        page = pending["page"]
        # Unendorsed hypotheses and raw review messages are never long-term memory.
        product = {k: page[k] for k in ("name", "mode", "facts", "flows", "paths", "corrections")}
        product["positions"] = [p for p in page["positions"]
                                if marks.get(p["id"]) in ("primary", "secondary")]
        state["memory"] = dict(product=product, revision=pending["revision"],
                               marks={k: v for k, v in marks.items() if v != "open"})
    state["stage"] = (ROUNDS + ("complete",))[ROUNDS.index(stage) + 1]


def advance(state, command, root, data=None, *, api=github_first.api, fetch=research.fetch,
            overview=None, lang="zh", priors=()):
    """Validate the boundary before all discovery calls, including retries."""
    if command == "respond":
        respond(state, data)
        return
    if command == "restart":
        if state["stage"] != "complete":
            raise ValueError("Finish this cycle before starting the next")
        fresh = initial(state["memory"])
        state.clear()
        state.update(fresh)
        return
    stage = {"search": "map", "collect": "study"}.get(command, command)
    if state["pending"] or stage != state["stage"] or stage not in ROUNDS:
        raise ValueError("Stop here. Current round: " + state["stage"])
    if command == "search":
        state["search"] = github_first.search(scope(state), data, api)
    elif command == "collect":
        state["snapshot"] = dialogue.collect(data, state, api, fetch)
    else:
        present(state, stage, data, root, overview=overview, lang=lang, priors=priors)


def status(state):
    pending = state["pending"]
    summary = dict(round=state["stage"], awaiting_review=bool(pending),
                   revision=pending["revision"] if pending else None,
                   confirmed_product=bool(state["memory"]), changes=len(state["revisions"]))
    if not pending and state["revisions"] and state["stage"] != "complete":
        last = state["revisions"][-1]
        if last["stage"] == state["stage"] or (state["stage"] == "study" and "deepen" in last["marks"].values()):
            summary["requested_changes"] = {k: last[k] for k in ("comment", "notes", "marks")}
    return summary


def persist(base, state):
    if state["stage"] == "complete":
        story = state["reviews"]["options"]["page"]
        cases = state["reviews"]["study"]["page"]["cases"]
        index = novelty.index_issue(dict(story, cases=cases))
        atomic_write(base / "index" / (state["cycle"] + ".json"), dump(index))
        atomic_write(base / "runs" / (state["cycle"] + ".json"), dump(state))
    atomic_write(base / "session.json", dump(dict(state, fingerprint=digest(state))))


def run(args):
    root = args.project.resolve()
    base = root / ".alphadiff/hitl"
    if not root.is_dir() or any(p.is_symlink() for p in (base.parent, base, base / "runs", base / "index")):
        raise ValueError("Use a local product workspace")
    cmd = args.command
    if cmd in ("status", "memory", "read", "render", "context"):
        state = load(base)
        if cmd == "status":
            print(dump(status(state)))
        elif cmd == "memory":
            print(dump(state["memory"]))
        elif cmd == "read":
            source = state.get("snapshot", {}).get("sources", {}).get(args.source, {})
            if not source.get("text"):
                raise ValueError("No text for this approved source")
            print(source["text"])
        elif cmd == "context":
            print(dump({k: state[k] for k in ("reviews", "pending", "revisions")}))
        else:
            export(root, base, state, args)
        return
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = base / "writing.lock"
    lock.touch(exist_ok=False)
    try:
        state = load(base)
        data = read(args.input) if cmd != "restart" else None
        advance(state, cmd, root, data, overview=getattr(args, "overview", None),
                lang=getattr(args, "lang", "zh"), priors=getattr(args, "prior", ()))
        if cmd in ROUNDS:
            export(root, base, state, args)
        persist(base, state)
        if cmd == "search":
            print(dump(state["search"]["candidates"]))
        if cmd == "collect":
            for key, doc in state["snapshot"]["sources"].items():
                print(key, doc.get("error", doc["kind"]), "truncated" if doc.get("truncated") else "")
        print(dump(status(state)))
    finally:
        lock.unlink()


def export(root, base, state, args):
    if not state["pending"]:
        raise ValueError("No outstanding review")
    out = args.out or root / ("alphadiff-review-" + state["stage"] + ".html")
    if out.suffix.lower() != ".html" or out.resolve().is_relative_to(base.parent.resolve()) or out.is_symlink():
        raise ValueError("Keep the review HTML outside the private archive")
    brand = detect_brand(root) if args.theme == "auto" else None
    atomic_write(out, render_hitl.render(state, brand))
    print(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ROUNDS + ("status", "search", "collect", "respond", "render", "read", "memory", "context", "restart"):
        p = commands.add_parser(name)
        p.add_argument("--project", required=True, type=Path)
        if name in ROUNDS + ("search", "collect", "respond"):
            p.add_argument("--input", type=Path, required=True)
        if name in ROUNDS + ("render",):
            p.add_argument("--out", type=Path)
            p.add_argument("--theme", choices=("optiver", "auto"), default="optiver")
        if name == "product":
            p.add_argument("--overview", type=Path)
            p.add_argument("--lang", choices=("en", "zh"), default="zh")
        if name in ("study", "options"):
            p.add_argument("--prior", type=Path, action="append", default=[])
        if name == "read":
            p.add_argument("--source", required=True)
    try:
        run(parser.parse_args())
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
