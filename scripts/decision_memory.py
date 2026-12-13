"""Local, append-only decision records. Never included in shared project state."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import tempfile
from pathlib import Path

ID = re.compile(r"AD-[0-9]{4,}")
FOLLOW_UP = ("continue", "adjust")
CLOSED = ("complete", "stop")


def _folder(root: Path) -> Path:
    if not root.is_dir():
        raise ValueError(f"Project directory does not exist: {root}")
    parent = root / ".alphadiff"
    directory = parent / "decisions"
    if parent.is_symlink() or directory.is_symlink():
        raise ValueError("Decision storage cannot be a symlink")
    return directory


def _publish(directory: Path, filename: str, data: dict) -> None:
    """Publish a complete file only if its name is unused, even across processes."""
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Also protect new users whose target project has no .gitignore.
    try:
        with (directory / ".gitignore").open("x", encoding="utf-8") as ignore:
            ignore.write("*\n")
    except FileExistsError:
        pass
    tmp = tempfile.NamedTemporaryFile(dir=directory, mode="w", encoding="utf-8", delete=False)
    try:
        with tmp:
            json.dump(data, tmp, ensure_ascii=False, indent=2)
            tmp.write("\n")
        os.link(tmp.name, directory / filename)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _read(path: Path) -> dict:
    if path.is_symlink():
        raise ValueError(f"Unexpected symlink: {path.name}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid record {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected an object in {path.name}")
    return data


def _text(payload: dict, key: str, *, optional=False) -> str:
    value = payload.get(key, "")
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ValueError(f"{key} needs text")
    return value.strip()


def _date(value: str) -> str:
    try:
        if dt.date.fromisoformat(value).isoformat() == value:
            return value
    except (ValueError, TypeError):
        pass
    raise ValueError(f"Expected YYYY-MM-DD, got {value!r}")


def _decision(payload: dict) -> dict:
    result = {key: _text(payload, key) for key in ("question", "decision", "why", "expected", "revisit")}
    result["date"] = _date(payload.get("date", dt.date.today().isoformat()))
    result["review_on"] = _date(payload.get("review_on"))
    if result["review_on"] < result["date"]:
        raise ValueError("review_on cannot precede the decision")
    result["source"] = _text(payload, "source", optional=True)
    return result


def _review(payload: dict, previous_date: str) -> dict:
    status = _text(payload, "status")
    if status not in FOLLOW_UP + CLOSED:
        raise ValueError("Choose continue, adjust, complete or stop")
    date = _date(payload.get("date", dt.date.today().isoformat()))
    if date < previous_date:
        raise ValueError("Review date cannot precede the last entry")
    next_review = _text(payload, "next_review", optional=True)
    if status in FOLLOW_UP:
        if not next_review or _date(next_review) <= date:
            raise ValueError("Choose a later next_review date")
    elif next_review:
        raise ValueError("A closed decision cannot have a next_review date")
    return {
        "date": date, "status": status, "outcome": _text(payload, "outcome"),
        "effort": _text(payload, "effort", optional=True), "next_review": next_review,
    }


def _valid_id(key: str) -> str:
    if not isinstance(key, str) or not ID.fullmatch(key):
        raise ValueError("Expected a decision ID such as AD-0001")
    return key


def get_decision(root: Path, key: str, *, as_of: str | None = None) -> dict:
    """Reconstruct the timeline. as_of changes the due-date comparison only."""
    directory = _folder(root)
    path = directory / f"{_valid_id(key)}.json"
    if not path.is_file():
        raise ValueError(f"Decision {key} does not exist")
    data = _read(path)
    if data.get("id") != key or not data.get("date"):
        raise ValueError(f"Invalid record {path.name}")
    record = {"id": key, **_decision(data)}
    reviews = []
    status = "pending"
    due = record["review_on"]
    last = record["date"]
    files = sorted(directory.glob(f"{key}.review-*.json"), key=lambda p: (len(p.name), p.name))
    for n, file in enumerate(files, 1):
        if file.name != f"{key}.review-{n:04d}.json" or status in CLOSED:
            raise ValueError(f"Invalid review sequence for {key} near review {n}")
        raw = _read(file)
        if raw.get("id") != key or not raw.get("date"):
            raise ValueError(f"Invalid review {file.name}")
        review = _review(raw, last)
        reviews.append(review)
        status, last, due = review["status"], review["date"], review["next_review"]
    today = _date(as_of if as_of is not None else dt.date.today().isoformat())
    return {**record, "reviews": reviews, "status": status, "next_review": due or None,
            "due": bool(due and due <= today)}


def list_decisions(root: Path, *, as_of: str | None = None, due_only=False, search="") -> list[dict]:
    today = _date(as_of if as_of is not None else dt.date.today().isoformat())
    records = []
    for path in _folder(root).glob("AD-*.json"):
        if not ID.fullmatch(path.stem):
            continue
        item = get_decision(root, path.stem, as_of=today)
        if due_only and not item["due"]:
            continue
        values = [v for v in item.values() if isinstance(v, str)]
        values.extend(review["outcome"] for review in item["reviews"])
        if search.casefold() in "\n".join(values).casefold():
            records.append(item)
    return sorted(records, key=lambda d: (d["next_review"] or "9999-12-31", d["id"]))


def add_decision(root: Path, payload: dict) -> dict:
    directory = _folder(root)
    if "draft" in payload:
        drafts = report_drafts(root)
        if not any(payload["draft"] in d.values() for d in drafts.values()):
            raise ValueError("The brief changed. Refresh before recording this decision.")
    fields = _decision(payload)
    number = max((int(p.stem[3:]) for p in directory.glob("AD-*.json")
                  if ID.fullmatch(p.stem)), default=0) + 1
    while True:
        key = f"AD-{number:04d}"
        try:
            _publish(directory, f"{key}.json", {"id": key, **fields})
        except FileExistsError:
            number += 1
            continue
        return get_decision(root, key)


def review_decision(root: Path, key: str, payload: dict) -> dict:
    current = get_decision(root, key)
    if current["status"] in CLOSED:
        raise ValueError(f"{key} is closed. Record a new decision if circumstances changed.")
    reviews = current["reviews"]
    if payload.get("version", len(reviews)) != len(reviews):
        raise ValueError(f"{key} has a newer review. Refresh before saving.")
    last = reviews[-1]["date"] if reviews else current["date"]
    review = _review(payload, last)
    try:
        _publish(_folder(root), f"{key}.review-{len(reviews)+1:04d}.json", {"id": key, **review})
    except FileExistsError:
        raise ValueError(f"{key} has a newer review. Refresh before saving.") from None
    return get_decision(root, key)


def _draft(report: dict, item: dict, lang: str) -> dict:
    def pick(value):
        if isinstance(value, dict):
            return value.get(lang) or value.get("en") or value.get("zh")
        return value

    fields = {
        "question": pick(report["meta"]["title"]),
        "expected": pick(item["success"]),
        "source": f"{item['id']} · {pick(item['local_path'])}",
    }
    if item["verdict"] == "Fix":
        fields["question"] = pick(item["title"])
        fields["decision"] = pick(item["plan"])
        fields["why"] = f"{pick(item['our_gap'])}\n{pick(item['reproduce'])}"
        fields["source"] += f" · L{item['local_line']}"
        fields["revisit"] = ("按原步骤仍能复现，或回归测试失败。" if lang == "zh"
                             else "The original steps still fail or the regression test fails.")
        fields["review_on"] = dt.date.today().isoformat()
    else:
        fields["decision"] = f"{pick(item['title'])} · {pick(item['timebox'])}\n{pick(item['plan'])}"
        fields["why"] = f"{pick(item['our_gap'])}\n{pick(item['competitor_move'])}"
        fields["source"] += f" · {item['url']}"
        fields["revisit"] = pick(item["stop"])
    return fields


def report_drafts(root: Path) -> dict:
    """Offer only checked, actionable items. A hold or a legacy brief has no draft."""
    if __package__:
        from .build_report import load_report_payload
    else:
        from build_report import load_report_payload

    report = load_report_payload(root, strict=True)
    focus = report.get("focus", {}).get("decision_id")
    items = sorted(report.get("decisions", []), key=lambda d: d["id"] != focus)
    return {
        d["id"]: {lang: _draft(report, d, lang) for lang in ("en", "zh")}
        for d in items if d["id"] == focus or d["verdict"] == "Fix"
    }


def render_memory(root: Path, *, live=False, lang=None, demo=False) -> str:
    """Only the dedicated local page or an explicit private export gets the journal."""
    today = dt.date.today()
    state = {
        "project": root.name, "live": live, "demo": demo, "lang": lang, "today": today.isoformat(),
        "suggested": (today + dt.timedelta(days=7)).isoformat(),
        "records": list_decisions(root, as_of=today.isoformat()),
    }
    if live and (root / ".alphadiff" / "report_data.json").is_file():
        try:
            logged = {r["source"] for r in state["records"]}
            state["drafts"] = [
                {"id": key, **draft}
                for key, draft in report_drafts(root).items()
                if all(fields["source"] not in logged for fields in draft.values())
            ]
        except (OSError, ValueError):
            # A stale report must never prevent reviewing past decisions.
            state["stale"] = True
    template = Path(__file__).resolve().parents[1] / "templates" / "memory.html"
    encoded = json.dumps(state, ensure_ascii=False).replace("<", "\\u003c")
    return template.read_text(encoding="utf-8").replace("/*__MEMORY__*/ {}", encoded, 1)
