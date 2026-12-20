"""Evidence and scope checks for the four reviewable AlphaDiff documents."""
from __future__ import annotations

from urllib.parse import urlsplit

if __package__:
    from . import brief, fieldwork, github_first, product_context, research, strategy
    from .product_context import fields
    from .inspiration import group, prose
else:
    import brief, fieldwork, github_first, product_context, research, strategy
    from product_context import fields
    from inspiration import group, prose


def texts(values, limit=240):
    if not isinstance(values, list) or len(values) > 30:
        raise ValueError("Expected a short list")
    return [fields({"text": item}, text=limit)["text"] for item in values]


def references(row, key, known):
    ids = group(row, key, 1, 24)
    if any(not isinstance(i, str) or i not in known for i in ids) or len(ids) != len(set(ids)):
        raise ValueError("Unknown or repeated reference in " + key)
    return ids


def unique(row, seen):
    key = research.slug(row)
    if key in seen:
        raise ValueError("Use distinct review IDs")
    seen.add(key)
    return key


def product(data, project, overview=None):
    """Only grounded, locally checked observations can enter the facts list."""
    if overview and overview.suffix.lower() != ".md":
        raise ValueError("Expected a Markdown product overview")
    result = fields(data, name=70, audience=175, headline=85, summary=360, question=240, scope=350)
    result.update(mode="overview" if overview else "repository", facts={}, flows=[], paths=[], positions=[],
                  corrections=texts(data.get("corrections", [])))
    paths, ids = set(), set()
    for item in group(data, "facts", 1, 64):
        expected = {"id", "text", "label", "quote"}
        if not overview:
            expected.add("path")
        if not isinstance(item, dict) or set(item) != expected:
            raise ValueError("Expected a source label, summary and local evidence")
        fact = fields(item, text=195, label=80)
        key = unique(item, ids)
        if len(prose(item, "quote", 220)) < 5:
            raise ValueError("Use a meaningful excerpt")
        path, first, last = product_context.locate_example(None if overview else project, item, overview)
        paths.add(path)
        result["facts"][key] = dict(fact, lines=str(first) if first == last else f"{first}–{last}")
    flow_ids = set()
    for row in group(data, "flows", 1, 14):
        flow = fields(row, title=65, who=100, trigger=150, problem=200, outcome=150,
                      reuse=180, unknown=185)
        flow.update(id=unique(row, ids), steps=[])
        flow_ids.add(flow["id"])
        for raw in group(row, "steps", 2, 7):
            step = fields(raw, label=50, detail=180, kind=15)
            if step["kind"] not in ("available", "manual", "conditional", "placeholder"):
                raise ValueError("Distinguish observed, manual, conditional and placeholder steps")
            step["refs"] = references(raw, "refs", result["facts"])
            flow["steps"].append(step)
        result["flows"].append(flow)
    for row in group(data, "paths", 1, 8):
        path = fields(row, title=60)
        path["nodes"] = []
        for node in group(row, "nodes", 2, 6):
            item = fields(node, label=55, flow=61)
            if item["flow"] not in flow_ids:
                raise ValueError("Connect the overview to a reviewed flow")
            path["nodes"].append(item)
        result["paths"].append(path)
    for row in group(data, "positions", 1, 6):
        pos = fields(row, title=65, reason=190, counter=190, signal=190)
        pos.update(id=unique(row, ids), flows=references(row, "flows", flow_ids))
        result["positions"].append(pos)
    result["file_count"] = len(paths)
    # Facts are transformed to summaries. Never persist the raw paths or passages.
    fieldwork.check_fields({k: v for k, v in data.items() if k != "facts"}, {
        k: result[k] for k in ("name", "audience", "headline", "summary", "question", "scope",
                               "positions", "flows", "paths", "corrections")})
    return result


def profile(product_map):
    return dict(name=product_map["name"], areas={f["id"]: f["title"] for f in product_map["flows"]})


def directions(data, state):
    out = fields(data, headline=85, summary=360, question=240)
    out["directions"] = []
    seen, projects = set(), set()
    candidates = state["search"]["candidates"]
    areas = profile(state["memory"]["product"])["areas"]
    for raw in group(data, "directions", 1, 10):
        row = fields(raw, title=65, flow=61, why=200, unknown=220)
        if row["flow"] not in areas:
            raise ValueError("Choose a reviewed user task")
        row.update(id=unique(raw, seen), projects=[])
        for p in group(raw, "projects", 1, 10):
            if "website" in p:
                item = fields(p, website=230, name=100, role=12, reason=180)
                repo = research.public_url(item["website"])
                github_first.public(repo.removeprefix("https://"), state["memory"]["product"]["name"])
                if not row["projects"]:
                    raise ValueError("Lead each direction with a GitHub project")
            else:
                item = fields(p, repo=150, role=12, reason=180)
                repo = item["repo"]
                if repo not in candidates:
                    raise ValueError("Choose a repository from this search")
            if item["role"] not in ("peer", "adjacent") or repo in projects:
                raise ValueError("Choose distinct peers or adjacent projects from the search")
            projects.add(repo)
            row["projects"].append(item)
        out["directions"].append(row)
    fieldwork.check_fields(data, out)
    return out


def selected(state, stage, key, ident="id"):
    doc = state["reviews"][stage]
    return [i for i in doc["page"][key] if doc["marks"].get(i[ident]) != "skip"]


def collect(data, state, api=github_first.api, fetch=research.fetch):
    allowed = {p.get("repo", p.get("website")): (d["flow"], p["role"]) for d in selected(state, "map", "directions")
               for p in d["projects"]}
    products = group(data, "products", 1, 12)
    repos = set()
    # Check the entire reviewed scope before any network access.
    for row in products:
        if "repo" in row:
            repo = prose(row, "repo", 150)
        else:
            repo = research.public_url(prose(row, "website", 230))
            for source in group(row, "sources", 1, 8):
                url = research.public_url(prose(source, "url", 800))
                if "excerpt" in source or urlsplit(url).hostname != urlsplit(repo).hostname:
                    raise ValueError("Fetch first-party sources on the approved publisher host")
        if repo in repos or allowed.get(repo) != (row.get("capability"), row.get("role")):
            raise ValueError("This repo, role and workflow were not approved together")
        repos.add(repo)
    if set(data) != {"products"} or "repo" not in products[0]:
        raise ValueError("Lead with a reviewed GitHub product")
    labels, choices, docs = strategy.prepare(profile(state["memory"]["product"]), data,
                                             state["search"]["candidates"], api, reviewed=True)
    research.read_documents(docs, [], {}, fetch)
    return dict(products=labels, selection=choices, sources=docs)


def study(data, state):
    out = fields(data, headline=85, summary=360, question=240, scope=360)
    out["cases"] = []
    seen, run = set(), state["snapshot"]
    for raw in group(data, "cases", 1, 12):
        row = fields(raw, product=61, title=85, workflow=280, overlap=220, insight=250, limit=220)
        pid = row["product"]
        if pid not in run["selection"] or pid in seen:
            raise ValueError("Use distinct collected projects")
        seen.add(pid)
        row["facts"] = brief.checked_facts(run, pid, raw)
        out["cases"].append(row)
    if "repo" not in run["selection"][out["cases"][0]["product"]]:
        raise ValueError("Open the study with a GitHub case")
    fieldwork.check_fields(data, out)
    return out


def options(data, state):
    out = fields(data, headline=85, summary=360, question=240, topic=100)
    out["opportunities"] = []
    accepted = {c["product"] for c in selected(state, "study", "cases", "product")}
    seen = set()
    for raw in group(data, "opportunities", 0, 5):
        row = fields(raw, title=85, capability=61, existing=220, change=310, why=220,
                     against=230, test=230, stop=200)
        row["id"] = unique(raw, seen)
        row["from"] = references(raw, "from", accepted)
        if row["capability"] not in {state["snapshot"]["selection"][pid]["capability"]
                                     for pid in row["from"]}:
            raise ValueError("Anchor the change to the studied task")
        out["opportunities"].append(row)
    if not out["opportunities"]:
        out.update(fields(data, no_go=360))
    fieldwork.check_fields(data, out)
    return out
