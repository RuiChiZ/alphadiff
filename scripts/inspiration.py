"""Validate a product story against observations, independently of the code-review schema."""
from __future__ import annotations

import json
import re

if __package__:
    from .discover import folder
    from .history import atomic_write, digest
    from .review import required, safe_url
else:
    from discover import folder
    from history import atomic_write, digest
    from review import required, safe_url


def prose(obj, key, limit=360):
    text = required(obj, key)
    if len(text) > limit:
        raise ValueError(f"Shorten {key} to {limit} characters")
    return text


def group(obj, key, low, high):
    items = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(items, list) or not low <= len(items) <= high:
        raise ValueError(f"Expected {low}–{high} entries for {key}")
    return items


def normalized(text):
    return " ".join(text.split())


def cite(raw, products):
    key = required(raw, "source").lower()
    if key not in products:
        raise ValueError(f"Source not read in this discovery: {key}")
    product = products[key]
    quote = prose(raw, "quote", 300)
    if len(normalized(quote)) < 8 or normalized(quote) not in normalized(product["text"]):
        raise ValueError(f"Cannot match excerpt in {key}")
    return {"source": key, "quote": quote, "product": prose(raw, "product", 55),
            "observation": prose(raw, "observation", 220),
            "url": safe_url(product["url"]), "kind": product["kind"], "area": product["area"],
            "supplied": bool(product.get("supplied"))}


def check_story(snapshot, raw):
    if not isinstance(raw, dict) or raw.get("run_id") != snapshot["run_id"]:
        raise ValueError("Use the current discovery run_id")
    result = {k: prose(raw, k) for k in ("headline", "why", "focus", "scope")}
    result["run_id"] = snapshot["run_id"]
    products = snapshot["products"]
    peers = [cite(r, products) for r in group(raw, "peers", 0, 4)]
    if any(p["kind"] != "direct" for p in peers):
        raise ValueError("Peers must be direct alternatives")
    if "pattern" in raw:
        if len({p["url"] for p in peers}) < 2:
            raise ValueError("A shared pattern needs at least two distinct peer sources")
        result["pattern"] = prose(raw, "pattern", 300)
    result.update(peers=peers, ideas=[])
    seen = set()
    for idea in group(raw, "ideas", 1, 4):
        out = {k: prose(idea, k) for k in ("id", "title", "moment", "transfer", "fit",
                                         "experiment", "risk")}
        if not re.fullmatch(r"[a-z0-9-]{1,64}", out["id"]) or out["id"] in seen:
            raise ValueError("Use unique stable lowercase idea IDs")
        seen.add(out["id"])
        origins = [cite(r, products) for r in group(idea, "origins", 1, 3)]
        if not any(c["kind"] == "cross" for c in origins):
            raise ValueError("Each idea needs a product from another field")
        out["origins"] = origins
        demo = idea.get("demo")
        out["demo"] = {k: prose(demo, k, 200) for k in ("scene", "prompt")}
        options = [{k: prose(opt, k, 60 if k == "label" else 250) for k in ("label", "result")}
                   for opt in group(demo, "options", 2, 3)]
        if any(len({o[k] for o in options}) != len(options) for k in ("label", "result")):
            raise ValueError("The alternatives must demonstrate different results")
        out["demo"]["options"] = options
        result["ideas"].append(out)
    fields = {c["area"] for card in result["ideas"] for c in card["origins"] if c["kind"] == "cross"}
    if len(result["ideas"]) >= 2 and len(fields) < 2:
        raise ValueError("Explore at least two different fields before publishing multiple ideas")
    return result


def _signatures(idea):
    # Preserve previous discoveries even if the latest search did not find a given product.
    return {digest([c["source"], normalized(c["quote"])]) for c in idea["origins"]}


def compile_story(root, snapshot, path=None):
    library = folder(root) / "stories"
    archive = library / (snapshot["run_id"] + ".json")
    source = path or archive
    if not path and not archive.exists():
        return None
    raw = json.loads(source.read_text(encoding="utf-8"))
    story = check_story(snapshot, raw)
    if path:
        past = {}
        for old in sorted(library.glob("*.json")):
            if old.stem >= snapshot["run_id"]:
                continue
            for idea in json.loads(old.read_text(encoding="utf-8"))["ideas"]:
                past.setdefault(idea["id"], set()).update(_signatures(idea))
        for idea in story["ideas"]:
            if _signatures(idea) <= past.get(idea["id"], set()):
                raise ValueError(f"Already presented this idea with these observations: {idea['id']}")
        atomic_write(archive, json.dumps(story, indent=2, ensure_ascii=False) + "\n")
    return story
