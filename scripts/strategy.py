#!/usr/bin/env python3
"""Verify the current product map, discover GitHub projects and freeze a source snapshot."""
from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

if __package__:
    from . import research, github_first, product_context
    from .fieldwork import read, dump
    from .history import atomic_write, digest, valid_run_id
    from .inspiration import group, prose
    from .product_context import fields
else:
    import research
    import github_first
    import product_context
    from fieldwork import read, dump
    from history import atomic_write, digest, valid_run_id
    from inspiration import group, prose
    from product_context import fields


def start(work, data, root=None, overview=None):
    if root and (not root.is_dir() or work.resolve().is_relative_to(root.resolve())):
        raise ValueError("Keep research scratch files outside the product")
    facts = product_context.profile(data, root, overview)
    if work.is_symlink() or (work.exists() and any(work.iterdir())):
        raise ValueError("Start a new brief in a fresh directory")
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (work / "product.json").open("x", encoding="utf-8") as dest:
        dest.write(dump({"profile": facts, "fingerprint": digest(facts)}))
    return facts


def load_profile(work):
    local = read(work / "product.json")
    if local.get("fingerprint") != digest(local.get("profile")):
        raise ValueError("Product profile changed. Start a new brief")
    return local["profile"]


def search(work, queries, api=github_first.api):
    facts = load_profile(work)
    if (work / "run.json").exists():
        raise ValueError("Start a new search before collecting")
    result = github_first.search(facts, queries, api)
    result["profile_id"] = digest(facts)
    result["fingerprint"] = digest(result)
    atomic_write(work / "search.json", dump(result))
    return result


def check_mix(items, profile):
    core = [item for item in items if item.get("repo") and item["role"] in ("peer", "adjacent")]
    if (len(core) < 2 or len(core) * 2 <= len(items) or items[0]["role"] != "peer"
            or not items[0].get("repo") or len({c["repo"] for c in core}) != len(core)):
        raise ValueError("Lead with an open-source peer. Distinct GitHub peers and adjacent projects must "
                         "make up the majority, with at least two in total")
    if len({x["capability"] for x in core}) < min(2, len(profile["areas"])):
        raise ValueError("Cover multiple product areas across the GitHub projects")
    if sum(item["role"] == "cross" for item in items) > 1:
        raise ValueError("Keep distant analogies optional and secondary")


def prepare(facts, plan, candidates, api, *, reviewed=False):
    if not isinstance(plan, dict) or set(plan) - {"terms", "products", "records"}:
        raise ValueError("Use products, optional public records and optional local ranking terms")
    products, selection = [], {}
    for item in group(plan, "products", 1 if reviewed else 2, 12):
        key = research.slug(item)
        match = fields(item, role=10, why=180, capability=85)
        if match["role"] not in ("peer", "adjacent", "cross"):
            raise ValueError("Classify products by the user task")
        if match["capability"] not in facts["areas"]:
            raise ValueError("Connect each product to a mapped area")
        if key in selection:
            raise ValueError("Repeated product ID")
        p = {k: v for k, v in item.items() if k not in match}
        if "repo" in p:
            if set(p) != {"id", "name", "repo", "field", "sources"}:
                raise ValueError("GitHub projects use id, name, repo, field and sources")
            repo = p.pop("repo")
            public_docs, metadata = github_first.documents(item, candidates, api)
            p.update(sources=public_docs, commercial=False, website="https://github.com/" + repo)
            match.update(metadata)
        elif p.get("commercial") is not True:
            raise ValueError("Supplementary products must be documented commercial products")
        selection[key] = match
        products.append(p)
    if not reviewed:
        check_mix(list(selection.values()), facts)
    if "records" in plan:
        for record in group(plan, "records", 1, 4):
            if not isinstance(record, dict) or set(record) != {"id", "name", "sources"}:
                raise ValueError("Separate public worked examples from product documentation")
            products.append(dict(record, field="record", commercial=False))
    labels, docs = research.prepare({"products": products, "terms": plan.get("terms", [])}, external=True)
    for doc in docs.values():
        github_first.public(doc["url"].removeprefix("https://"), facts["name"])
    return labels, selection, docs


def collect(work, plan, get=research.fetch, api=github_first.api):
    facts = load_profile(work)
    results = read(work / "search.json")
    fingerprint = results.pop("fingerprint", None)
    if fingerprint != digest(results) or results.get("profile_id") != digest(facts):
        raise ValueError("Search does not match this product profile")
    dest = work / "run.json"
    lock = work / "collecting.lock"
    lock.touch(exist_ok=False)
    try:
        if dest.exists():
            raise ValueError("Already collected. Start a fresh workspace")
        labels, selection, docs = prepare(facts, plan, results["candidates"], api)
        research.read_documents(docs, plan.get("terms", []), {}, get)
        now = dt.datetime.now(dt.timezone.utc)
        run = dict(schema_version="0.8", run_id=now.strftime("%Y%m%dT%H%M%S%fZ"),
                   date=now.date().isoformat(), profile=facts, selection=selection, products=labels,
                   probes=results["probes"], sources=docs)
        run["fingerprint"] = digest(run)
        atomic_write(dest, dump(run))
        return run
    finally:
        lock.unlink()


def verify(run):
    if (run.get("schema_version") != "0.8" or not valid_run_id(run.get("run_id"))
            or run.get("fingerprint") != digest({k: v for k, v in run.items() if k != "fingerprint"})):
        raise ValueError("Invalid or changed strategy snapshot")
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("inspect").add_argument("--project", type=Path, required=True)
    for name, param in (("start", "profile"), ("search", "queries"), ("collect", "plan"), ("read", "source")):
        cmd = commands.add_parser(name)
        cmd.add_argument("--work", type=Path, required=True)
        cmd.add_argument("--" + param, type=str if name == "read" else Path, required=True)
        if name == "start":
            mode = cmd.add_mutually_exclusive_group(required=True)
            mode.add_argument("--project", type=Path)
            mode.add_argument("--overview", type=Path, help="Check selected quotes against a product overview in Markdown")
            mode.add_argument("--partial", action="store_true", help="No current repository available")
    args = parser.parse_args()
    try:
        if args.action == "inspect":
            print("\n".join(product_context.surfaces(args.project)))
        elif args.action == "start":
            facts = start(args.work, read(args.profile), args.project, args.overview)
            print("Product areas mapped:", len(facts["areas"]), "· files verified:",facts["verified_files"])
        elif args.action == "search":
            result = search(args.work, read(args.queries))
            for item in result["candidates"].values():
                print(item["repo"], item["license"], item["description"][:96])
        elif args.action == "collect":
            snap = collect(args.work, read(args.plan))
            print(snap["run_id"])
            for key, doc in snap["sources"].items():
                print(key, doc.get("error", doc["kind"]), "truncated" if doc.get("truncated") else "")
            return int(any("error" in d for d in snap["sources"].values()))
        else:
            doc = verify(read(args.work / "run.json"))["sources"].get(args.source, {})
            if not doc.get("text"):
                raise ValueError("No text for this source")
            print(doc["text"])
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
