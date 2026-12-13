"""Check citations against the local snapshot without contacting any service."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


def web_url(value: Any) -> bool:
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return False
    try:
        url = urlsplit(value)
        return url.scheme in ("http", "https") and bool(url.hostname) and url.username is None
    except ValueError:
        return False


def source_index(signals: dict) -> dict[str, list[str]]:
    """Index only collector fields. Only issue text may support a direct quote."""
    index: dict[str, list[str]] = {}

    def add(url, *texts):
        if web_url(url):
            index.setdefault(url, []).extend(text for text in texts if isinstance(text, str))

    for target in _records(signals, "targets"):
        add(target.get("url"))
        for group in ("documents", "commits", "releases", "dependency_changes", "pulls", "hn_threads"):
            for item in _records(target, group):
                add(item.get("url"))
        for issue in _records(target, "issues"):
            url = issue.get("url")
            add(url, issue.get("title"), issue.get("body_excerpt"))
            for comment in _records(issue, "top_comments"):
                add(comment.get("url") or url, comment.get("excerpt"))
    return index


def _present(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_present(value.get(lang)) for lang in ("en", "zh"))
    return isinstance(value, str) and bool(value.strip())


def _records(data: dict, key: str) -> list[dict]:
    items = data.get(key, [])
    if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
        raise ValueError(f"{key} must be a list of objects")
    return items


def _local_line(root: Path | None, decision: dict) -> int | None:
    """Resolve a unique literal source line without copying project contents into the brief."""
    path = decision.get("local_path")
    anchor = decision.get("local_anchor")
    if not root or not isinstance(path, str) or not isinstance(anchor, str):
        return None
    if not anchor.strip() or len(anchor.splitlines()) != 1:
        return None
    relative = Path(path)
    if relative.is_absolute() or any(part in ("..", ".git", ".alphadiff") for part in relative.parts):
        return None
    root = root.resolve()
    try:
        source = (root / relative).resolve(strict=True)
        if not source.is_relative_to(root) or not source.is_file():
            return None
        if any(part in (".git", ".alphadiff") for part in source.relative_to(root).parts):
            return None
        if source.stat().st_size > 2_000_000:
            return None
        found = None
        with source.open(encoding="utf-8") as stream:
            for number, line in enumerate(stream, 1):
                if "\x00" in line:
                    return None
                if line.strip() == anchor.strip():
                    if found is not None:
                        return None
                    found = number
        return found
    except (OSError, UnicodeError, ValueError, RuntimeError):
        return None


def audit_report(report: dict, signals: dict, *, root: Path | None = None) -> list[str]:
    """Annotate the public report with match flags, never with the private snapshot."""
    sources = source_index(signals)
    errors = []
    checked = 0
    matched = 0

    def require(item, path, *keys):
        for key in keys:
            if not _present(item.get(key)):
                errors.append(f"{path}.{key} is required")

    def check(item, path, *, quote=False):
        nonlocal checked, matched
        checked += 1
        url = item.get("url")
        ok = web_url(url) and url in sources
        if not ok:
            errors.append(f"{path}.url missing or absent from snapshot")
        elif quote:
            text = item.get("quote")
            ok = isinstance(text, str) and bool(text.strip()) and any(
                text in (excerpt or "") for excerpt in sources[url]
            )
            if not ok:
                errors.append(f"{path}.quote must be an exact excerpt at its URL")
        item["matched"] = ok
        matched += int(ok)

    if not isinstance(report, dict):
        raise ValueError("report_data.json must contain an object")
    for key in ("meta", "executive_verdict", "capability_matrix", "appendix"):
        if not isinstance(report.get(key, {}), dict):
            raise ValueError(f"{key} must be an object")
    require(report.get("meta", {}), "meta", "project", "title")
    require(report.get("executive_verdict", {}), "executive_verdict", "headline")
    decisions = {}
    for i, decision in enumerate(_records(report, "decisions")):
        path = f"decisions[{i}]"
        key = decision.setdefault("id", f"DEC-{i+1}")
        if not isinstance(key, str) or not key.strip() or key in decisions:
            raise ValueError(f"{path}.id must be a unique nonempty string")
        decisions[key] = decision
        require(decision, path, "title", "our_gap", "plan")
        decision.pop("local_line", None)
        verdict = decision.get("verdict")
        if verdict == "Fix":
            require(decision, path, "reproduce", "success", "local_path", "local_anchor")
            checked += 1
            line = _local_line(root, decision)
            decision["matched"] = line is not None
            if line is None:
                errors.append(f"{path}.local_anchor must match one unique line in a project file at local_path")
            else:
                decision["local_line"] = line
                matched += 1
            if decision.get("url") or decision.get("competitor_move"):
                errors.append(f"{path} is a local Fix. Use reproduce and local_path without competitor evidence.")
        else:
            require(decision, path, "competitor_move")
            if verdict not in ("Copy", "Counter", "Avoid", "Ignore"):
                errors.append(f"{path}.verdict must be Fix, Copy, Counter or Avoid")
            check(decision, path)
    fixes = [d["id"] for d in decisions.values() if d.get("verdict") == "Fix"]
    if fixes and "focus" not in report:
        raise ValueError("Set focus.decision_id to the first Fix to tackle")
    if "focus" in report:
        focus = report["focus"]
        if not isinstance(focus, dict) or "decision_id" not in focus:
            raise ValueError("focus.decision_id must be a decision ID or null")
        key = focus["decision_id"]
        active = [d["id"] for d in decisions.values() if d.get("verdict") in ("Copy", "Counter")]
        if fixes and (key not in fixes or active):
            raise ValueError("Focus on a Fix first. Move new experiments to a later brief.")
        if key is None and active:
            raise ValueError("A hold cannot include an active decision")
        if len(active) > 1:
            raise ValueError("A focused report can include only one active decision")
        if key is None:
            require(focus, "focus", "revisit")
        elif key not in fixes:
            if key not in active:
                raise ValueError("focus.decision_id must reference a Fix, Copy or Counter decision")
            require(decisions[key], f"decision {key}", "timebox", "success", "stop", "local_path")
    for i, item in enumerate(_records(report, "voice_of_customer")):
        check(item, f"voice_of_customer[{i}]", quote=True)
    matrix = report.get("capability_matrix", {})
    _records(matrix, "competitors")
    for i, row in enumerate(_records(matrix, "rows")):
        cells = row.get("competitors", {})
        if not isinstance(cells, dict) or not isinstance(row.get("ours", {}), dict):
            raise ValueError(f"capability_matrix.rows[{i}] requires object cells")
        for name, cell in cells.items():
            if not isinstance(cell, dict):
                raise ValueError(f"capability_matrix.rows[{i}].competitors.{name} must be an object")
            check(cell, f"capability_matrix.rows[{i}].competitors.{name}")
    for i, ref in enumerate(_records(report.get("appendix", {}), "raw_sources")):
        check(ref, f"appendix.raw_sources[{i}]")
    for i, stack in enumerate(_records(report, "stack_xray")):
        if not isinstance(stack.get("stack", []), list):
            raise ValueError(f"stack_xray[{i}].stack must be a list")
        if not stack.get("is_ours") or stack.get("url"):
            check(stack, f"stack_xray[{i}]")
    if not checked and "focus" not in report:
        errors.append("Include a cited decision or explicitly hold with focus.decision_id set to null")
    report["audit"] = {"checked": checked, "matched": matched}
    return errors
