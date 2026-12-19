"""Durable, source-scoped observations. Disappearing from a sample is not a deletion."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import re
import tempfile
from pathlib import Path


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        tmp = Path(f.name)
        try:
            f.write(text)
            f.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def valid_run_id(run_id) -> bool:
    return isinstance(run_id, str) and re.fullmatch(r"[0-9]{8}T[0-9]{12}Z", run_id) is not None


def read_latest(root: Path) -> dict:
    path = root / ".alphadiff/latest_signals.json"
    if not path.exists():
        return {}
    # Never turn a broken state file into an apparently successful new baseline.
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Invalid snapshot: {path}")
    if data.get("schema_version") == "0.3":
        return {}
    if (data.get("schema_version") != "0.4" or not valid_run_id(data.get("run_id"))
            or not isinstance(data.get("sources"), dict) or not data["sources"]):
        raise ValueError(f"Unrecognized snapshot: {path}")
    return data


def persist(root: Path, data: dict) -> None:
    folder = root / ".alphadiff"
    runs = folder / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    lock = folder / "publishing.lock"
    # Guard concurrent workbench and CLI syncs. Refuse to replace a newer baseline.
    lock.touch(exist_ok=False)
    try:
        if read_latest(root).get("run_id") != data["previous_run"]:
            raise RuntimeError("Another sync finished first. Retry against the new baseline.")
        text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        path = runs / (data["run_id"] + ".json")
        if path.exists():
            raise FileExistsError(path)
        latest = folder / "latest_signals.json"
        if data["previous_run"] is None and latest.exists():
            atomic_write(runs / ("legacy-" + data["run_id"] + ".json"), latest.read_text(encoding="utf-8"))
        atomic_write(path, text)
        atomic_write(latest, text)
    finally:
        lock.unlink()


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def observations(target: dict, hn: bool = False):
    """Yield stable identities and material fields, excluding counters and sampling order."""
    if hn:
        for story in target["hn_threads"]:
            yield "story/" + story["url"].split("id=")[-1], story["title"], story["url"], {}
        return
    if target.get("readme_excerpt"):
        yield "readme", "README", target["readme_url"], {"content": target["readme_hash"]}
    for name, info in target.get("manifests", {}).items():
        yield "manifest/" + name, name, info["url"], {"content": info["hash"]}
    for commit in target["commits"]:
        yield "commit/" + commit["sha"], commit["message"], commit["url"], {}
    for rel in target["releases"]:
        yield "release/" + rel["tag"], rel["name"], rel["url"], {"body": rel["body_hash"]}
    for group, kind in (("issues", "issue"), ("pulls", "pull")):
        for item in target[group]:
            fields = {"state": item["state"], "body": item["body_hash"],
                      "labels": sorted(item["labels"]), "comments": item["comments"]}
            if "comment_hash" in item:
                fields["discussion"] = item["comment_hash"]
            yield f"{kind}/{item['number']}", item["title"], item["url"], fields


def compare(key: str, old: dict, target: dict, run_id: str, *, hn: bool = False,
            error: str = "", skipped: bool = False) -> dict:
    """Each source commits independently. Failed observations never enter its index."""
    result = {**old, "status": "skipped" if skipped else "failed", "error": error,
              "events": [], "unchanged": 0, "observed": 0}
    if error or skipped:
        return result
    previous = old.get("index", {})
    index = previous.copy()
    first = not old.get("last_success")
    result.update(status="ok", last_success=run_id, index=index)
    for suffix, title, url, fields in observations(target, hn):
        ident = f"{key}/{suffix}"
        before = previous.get(ident)
        after = {"title": title, **fields}
        # A shallow scan does not observe comment text. Fetching it for the
        # first time also does not prove a discussion changed.
        if before and "discussion" in before and "discussion" not in after:
            after["discussion"] = before["discussion"]
        index[ident] = after
        result["observed"] += 1
        changes = {}
        if before is not None:
            changes = {k: [before[k], v] for k, v in after.items() if k in before and before[k] != v}
            if not changes:
                result["unchanged"] += 1
                continue
        event = "baseline" if first else "new" if before is None else "changed"
        result["events"].append({"id": ident, "type": event, "title": title,
                                 "url": url, "changes": changes})
    return result


@dataclass(frozen=True)
class Excerpt:
    text: str
    url: str
    author: str = ""


def evidence(data: dict) -> dict[str, list[Excerpt]]:
    """Resolve citations against successful sources, preserving comment permalinks."""
    items = {}
    for t in data["targets"]:
        for hn, key in ((False, t["key"]), (True, t["hn_key"])):
            if data["sources"][key]["status"] != "ok":
                continue
            for suffix, title, url, _ in observations(t, hn):
                items[f"{key}/{suffix}"] = [Excerpt(title, url)]
            if hn:
                continue
            if t["readme_excerpt"]:
                items[f"{key}/readme"].append(Excerpt(t["readme_excerpt"], t["readme_url"]))
            for name, meta in t["manifests"].items():
                items[f"{key}/manifest/{name}"].append(Excerpt(meta["excerpt"], meta["url"]))
            for r in t["releases"]:
                items[f"{key}/release/{r['tag']}"].append(Excerpt(r["excerpt"], r["url"]))
            for group, kind in (("issues", "issue"), ("pulls", "pull")):
                for item in t[group]:
                    parts = items[f"{key}/{kind}/{item['number']}"]
                    parts.append(Excerpt(item["body_excerpt"], item["url"]))
                    for comment in item["top_comments"]:
                        parts.append(Excerpt(comment["excerpt"], comment["url"] or item["url"],
                                             comment["author"]))
    return items
