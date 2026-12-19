"""Bind agent-authored product judgments to observations and checked-out source."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .history import atomic_write, evidence
else:
    from history import atomic_write, evidence

VERDICTS = ("keep", "revise", "drop", "investigate")
CONFIDENCE = ("high", "medium", "low")


def required(obj, key):
    text = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise ValueError(f"Missing text: {key}")
    return text.strip()


def entries(obj, key):
    items = obj.get(key)
    if not isinstance(items, list) or not items:
        raise ValueError(f"Expected a nonempty list: {key}")
    return items


def safe_url(value):
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Expected an HTTPS source link")
    return value


def citation(item, available):
    ident = required(item, "id")
    if ident not in available:
        raise ValueError(f"Source unavailable in this run: {ident}")
    quote = required(item, "quote")
    match = next((part for part in available[ident] if quote in part.text), None)
    if len(quote) < 6 or not match:
        raise ValueError(f"Quote not found in {ident}: {quote[:60]}")
    return {"id": ident, "quote": quote, "url": safe_url(match.url),
            "author": match.author, "reason": required(item, "reason")}


def locate(root: Path, item: dict) -> dict:
    name, needle = required(item, "path"), required(item, "anchor")
    relative = Path(name)
    path = (root / relative).resolve()
    if (relative.is_absolute() or not path.is_relative_to(root) or not path.is_file()
            or any(part in {".git", ".alphadiff"} for part in path.relative_to(root).parts)):
        raise ValueError(f"Expected a project source file: {name}")
    lines = path.read_text(encoding="utf-8").splitlines()
    matches = [num for num, line in enumerate(lines, 1) if needle in line]
    if len(matches) != 1:
        raise ValueError(f"Expected one matching line in {name}: {needle}")
    return {"path": path.relative_to(root).as_posix(), "anchor": needle,
            "line": matches[0], "finding": required(item, "finding")}


def validate(root: Path, snapshot: dict, review: dict) -> list:
    if not isinstance(review, dict) or review.get("run_id") != snapshot["run_id"]:
        raise ValueError("Review run_id does not match latest_signals.json")
    available = evidence(snapshot)
    fresh = {ev["id"] for source in snapshot["sources"].values() for ev in source["events"]}
    decisions = review.get("decisions")
    if not isinstance(decisions, list) or len(decisions) > 3:
        raise ValueError("Expected 0–3 decisions")
    checked = []
    for raw in decisions:
        card = {k: required(raw, k) for k in ("id", "title", "prior", "verdict", "confidence",
                                              "rationale", "unknown", "action")}
        if not re.fullmatch(r"[A-Za-z0-9_-]+", card["id"]) or any(
                d["id"] == card["id"] for d in checked):
            raise ValueError("Invalid or duplicate decision id")
        if card["verdict"] not in VERDICTS or card["confidence"] not in CONFIDENCE:
            raise ValueError("Invalid verdict or confidence")
        card["support"] = [citation(x, available) for x in entries(raw, "support")]
        if raw.get("counter") == [] and card["verdict"] == "investigate" and card["confidence"] == "low":
            card["counter"] = []
            card["search_gap"] = required(raw, "search_gap")
        else:
            card["counter"] = [citation(x, available) for x in entries(raw, "counter")]
        quotes = [(c["id"], c["quote"]) for c in card["support"] + card["counter"]]
        if len(set(quotes)) != len(quotes):
            raise ValueError("Duplicated citation in decision")
        if not any(key in fresh for key, _ in quotes):
            raise ValueError("Decision requires baseline, new or changed evidence in this run")
        card["local"] = [locate(root.resolve(), item) for item in entries(raw, "local")]
        card["acceptance"] = entries(raw, "acceptance")
        if not all(isinstance(x, str) and x.strip() for x in card["acceptance"]):
            raise ValueError("Each acceptance check needs text")
        checked.append(card)
    return checked


def compile_review(root, snapshot, review_path=None):
    """Rebuilding one run is repeatable. Never reuse a previous run's advice."""
    folder = root / ".alphadiff/reviews"
    archive = folder / (snapshot["run_id"] + ".json")
    source = review_path or archive
    result = {"run_id": snapshot["run_id"], "decisions": []}
    if review_path or archive.exists():
        raw = json.loads(source.read_text(encoding="utf-8"))
        result["decisions"] = validate(root, snapshot, raw)
    if review_path:
        atomic_write(archive, json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def affected_decisions(root: Path, snapshot: dict) -> list:
    """Find prior judgments whose cited evidence actually changed in this run."""
    changed = {e["id"] for s in snapshot["sources"].values()
               for e in s["events"] if e["type"] == "changed"}
    if not changed:
        return []
    available = evidence(snapshot)
    seen = set()
    affected = []
    for path in sorted((root / ".alphadiff/reviews").glob("*.json"), reverse=True):
        if path.stem >= snapshot["run_id"]:
            continue
        for decision in json.loads(path.read_text(encoding="utf-8"))["decisions"]:
            if decision["id"] in seen:
                continue
            seen.add(decision["id"])
            for ref in decision["support"] + decision["counter"]:
                if ref["id"] in changed:
                    parts = available[ref["id"]]
                    affected.append({
                        "decision": decision["id"], "title": decision["title"],
                        "source": ref["id"], "previous_run": path.stem, "url": parts[0].url,
                        "quote_present": any(ref["quote"] in p.text for p in parts),
                    })
    return affected
