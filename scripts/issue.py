"""Check an editorial issue against its local, source-scoped research snapshots."""
from __future__ import annotations

import json

if __package__:
    from .history import atomic_write, digest
    from .inspiration import group, normalized, prose
    from .research import folder, public_url
else:
    from history import atomic_write, digest
    from inspiration import group, normalized, prose
    from research import folder, public_url

FIRST_PARTY = ("product", "help", "reference", "release")


def demo(raw):
    options = []
    for opt in group(raw, "options", 2, 3):
        options.append({k: prose(opt, k, n) for k, n in
                        (("label", 36), ("title", 84), ("body", 210), ("outcome", 180))})
    for key in ("label", "outcome"):
        if len({o[key] for o in options}) < len(options):
            raise ValueError("Provide distinct choices and outcomes")
    return {"prompt": prose(raw, "prompt", 130), "options": options}


def document(snapshot, pid, key):
    doc = snapshot["sources"].get(key, {})
    if doc.get("product") != pid or doc.get("error"):
        raise ValueError(f"Unavailable or unrelated source: {key}")
    public_url(doc["url"])
    return doc


def evidence(snapshot, pid, raw):
    key = prose(raw, "source", 125)
    doc = document(snapshot, pid, key)
    if not doc.get("text") or doc["kind"] == "screenshot":
        raise ValueError("A claim needs text evidence")
    quote = prose(raw, "quote", 340)
    if len(normalized(quote)) < 10 or normalized(quote) not in normalized(doc["text"]):
        raise ValueError(f"Quote not found in {key}")
    return {"source": key, "quote": quote}


def exhibit(snapshot, pid, raw):
    out = {"title": prose(raw, "title", 100), "caption": prose(raw, "caption", 240)}
    if "image" in raw:
        key = prose(raw, "image", 125)
        doc = document(snapshot, pid, key)
        if doc["kind"] != "screenshot" or not doc.get("png"):
            raise ValueError("Missing product screenshot")
        out["image"] = key
    else:
        out["rows"] = [{"label": prose(v, "label", 52), "value": prose(v, "value", 140)}
                       for v in group(raw, "rows", 2, 4)]
    return out


def checked_facts(snapshot, pid, card):
    product = snapshot["products"][pid]
    facts = []
    refs = set()
    for claim in group(card, "facts", 2, 4):
        citations = [evidence(snapshot, pid, e) for e in group(claim, "evidence", 1, 3)]
        refs.update(c["source"] for c in citations)
        facts.append({"text": prose(claim, "text", 310), "evidence": citations})
    docs = [snapshot["sources"][key] for key in refs]
    if product["commercial"] and not any(d["kind"] in FIRST_PARTY for d in docs):
        raise ValueError(f"Need first-party documentation for {pid}")
    return facts


def check_issue(snapshot, raw, *, external=False):
    if not isinstance(raw, dict) or raw.get("run_id") != snapshot["run_id"]:
        raise ValueError("Use this research run_id")
    if external and set(raw) - {"run_id", "headline", "lead", "scope", "cover", "cases", "patterns", "topic"}:
        raise ValueError("A public story cannot include a project or application")
    out = {"run_id": snapshot["run_id"], "headline": prose(raw, "headline", 90),
           "lead": prose(raw, "lead", 250), "scope": prose(raw, "scope", 360),
           "cases": [], "patterns": []}
    if external:
        out["topic"] = prose(raw, "topic", 100)
    out["cover"] = (None if external and isinstance(raw.get("cover"), dict) and "recount" in raw["cover"]
                    else demo(raw.get("cover")))
    seen, roles = set(), set()
    commercial_peer = False
    for card in group(raw, "cases", 2, 5):
        pid = prose(card, "product", 61)
        product = snapshot["products"].get(pid)
        if not product or pid in seen:
            raise ValueError(f"Unknown or repeated product: {pid}")
        seen.add(pid)
        roles.add(product["field"].strip().casefold() if external else product["role"])
        facts = checked_facts(snapshot, pid, card)
        if product["commercial"] and (external or product["role"] == "peer"):
            commercial_peer = True
        out["cases"].append({"product": pid, "title": prose(card, "title", 98),
                             "intro": prose(card, "intro", 250), "facts": facts,
                             "exhibit": exhibit(snapshot, pid, card.get("exhibit")),
                             "insight": prose(card, "insight", 260)})
    if external:
        if len(roles) < 2 or not commercial_peer:
            raise ValueError("Research at least two different fields and one commercial product")
    elif not commercial_peer or "cross" not in roles:
        raise ValueError("Include a documented commercial peer and a product from another field")
    for pattern in group(raw, "patterns", 1, 3):
        products = group(pattern, "products", 2, 5)
        if (not all(isinstance(p, str) and p in seen for p in products)
                or len(set(products)) != len(products)):
            raise ValueError("Connect at least two distinct featured products")
        out["patterns"].append({"title": prose(pattern, "title", 96),
                                "text": prose(pattern, "text", 320), "products": products})
    if external:
        return out
    out["application"] = application(raw.get("application"))
    return out


def application(app):
    sizes = (("title", 110), ("fit", 300), ("trial", 260))
    out = {k: prose(app, k, size) for k, size in sizes}
    out["demo"] = demo(app.get("demo"))
    return out


def signatures(issue):
    return {digest([c["product"], normalized(e["quote"])]) for c in issue["cases"]
            for fact in c["facts"] for e in fact["evidence"]}


def compile_issue(root, snapshot, path=None):
    library = folder(root) / "issues"
    archive = library / (snapshot["run_id"] + ".json")
    if path is None and not archive.exists():
        raise ValueError("Research collected. Write an issue and pass --issue FILE to publish it.")
    raw = json.loads((path or archive).read_text(encoding="utf-8"))
    issue = check_issue(snapshot, raw)
    if path:
        seen = set()
        for prev in library.glob("*.json"):
            if prev.stem < snapshot["run_id"]:
                seen.update(signatures(json.loads(prev.read_text(encoding="utf-8"))))
        if signatures(issue) <= seen:
            raise ValueError("All passages appeared in earlier issues. Find new material.")
        atomic_write(archive, json.dumps(issue, ensure_ascii=False, indent=2) + "\n")
    return issue
