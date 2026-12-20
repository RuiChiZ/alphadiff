"""Validate and publish a product-led brief. No network or historical prompts."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re

if __package__:
    from . import fieldwork, issue, novelty, strategy
    from .history import atomic_write, digest, valid_run_id
    from .report_theme import detect_brand
    from .render_strategy import render
else:
    import fieldwork, issue, novelty, strategy
    from history import atomic_write, digest, valid_run_id
    from report_theme import detect_brand
    from render_strategy import render


def folder(root):
    return root / ".alphadiff/strategy"


def latest_id(root):
    path = folder(root) / "latest"
    if not path.exists():
        return ""
    ident = path.read_text(encoding="utf-8").strip()
    if not valid_run_id(ident):
        raise ValueError("Invalid strategy pointer")
    return ident


def evidence(run, obj):
    refs = []
    for ref in issue.group(obj, "evidence", 1, 4):
        pid = issue.prose(ref, "source", 125).split("/")[0]
        if pid in run["selection"] or pid not in run["products"]:
            raise ValueError("Use public records for the worked example, separate from product claims")
        refs.append(issue.evidence(run, pid, ref))
    return refs


def number(obj, key):
    value = obj.get(key)
    try:
        if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,6})?", str(value)):
            raise ValueError("Use a decimal number for " + key)
        return Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid number") from exc


def quoted_number(value, refs):
    tokens = re.findall(r"(?<![\d.])-?\d+(?:\.\d+)?", " ".join(r["quote"] for r in refs))
    if not any(Decimal(t) == value for t in tokens):
        raise ValueError("The plotted value is missing from its own evidence")


def example(run, raw):
    data = strategy.fields(raw, prompt=120, context=220)
    if raw.get("kind") not in ("illustration", "record"):
        raise ValueError("Label the example as a public record or a fictional illustration")
    data["kind"] = raw["kind"]
    real = raw["kind"] == "record"
    if real:
        data["evidence"] = evidence(run, raw)
    if "band" in raw:
        band = raw["band"]
        if not isinstance(band, dict):
            raise ValueError("Provide a reference band")
        mid, margin = number(band, "mid"), number(band, "margin")
        if margin <= 0:
            raise ValueError("Provide a positive half-width")
        unit = issue.prose(band, "unit", 12)
        if real:
            quoted_number(mid, data["evidence"])
        data["band"] = dict(mid=mid, margin=margin, unit=unit)
    data["options"] = []
    for option in issue.group(raw, "options", 2, 3):
        out = strategy.fields(option, label=32, title=86, body=180, outcome=170)
        if real:
            out["evidence"] = evidence(run, option)
        if "band" in data:
            out["value"] = number(option, "value")
            if real:
                quoted_number(out["value"], out["evidence"])
        data["options"].append(out)
    for key in ("label", "outcome"):
        if len({item[key] for item in data["options"]}) != len(data["options"]):
            raise ValueError("Provide distinct choices and outcomes")
    return data


def checked_facts(run, pid, card):
    facts = issue.checked_facts(run, pid, card)
    if "repo" in run["selection"][pid]:
        cited = {r["source"].split("/", 1)[1] for fact in facts for r in fact["evidence"]}
        for fact in facts:
            for ref in fact["evidence"]:
                strategy.github_first.check_lines(run["sources"][ref["source"]], ref["quote"])
        code = set(run["selection"][pid]["implementations"])
        if not cited.intersection(code) or not cited.difference(code):
            raise ValueError("Cite a code passage and a separate product document for each GitHub project")
    return facts


def validate(run, raw):
    strategy.verify(run)
    out = strategy.fields(raw, topic=100, headline=78, lead=230, scope=380)
    if raw.get("run_id") != run["run_id"]:
        raise ValueError("Write the brief against the current run_id")
    out.update(run_id=run["run_id"], cases=[], opportunities=[])
    if "demo" in raw:
        out["demo"] = example(run, raw["demo"])
    match = run["selection"]
    seen = set()
    for card in issue.group(raw, "cases", 2, 5):
        case = strategy.fields(card, product=61, title=85, insight=230, limit=200)
        pid = case["product"]
        if pid not in match or pid in seen:
            raise ValueError("Feature distinct shortlisted products")
        case["facts"] = checked_facts(run, pid, card)
        if "image" in card:
            key = issue.prose(card, "image", 125)
            doc = issue.document(run, pid, key)
            if doc["kind"] != "screenshot" or not doc.get("png"):
                raise ValueError("Expected a screenshot from this product")
            case.update(image=key, caption=issue.prose(card, "caption", 170))
        seen.add(pid)
        out["cases"].append(case)
    strategy.check_mix([match[c["product"]] for c in out["cases"]], run["profile"])
    peers = {k for k in seen if match[k].get("repo") and match[k]["role"] == "peer"}
    for idea in issue.group(raw, "opportunities", 1, 3):
        item = strategy.fields(idea, title=86, capability=70, change=310, test=230, stop=190)
        if item["capability"] not in run["profile"]["areas"]:
            raise ValueError("Anchor ideas in the existing product")
        ids = issue.group(idea, "from", 1, len(seen))
        if (not all(isinstance(p, str) and p in seen for p in ids)
                or len(set(ids)) != len(ids) or not peers.intersection(ids)):
            raise ValueError("Ground each idea in at least one featured peer")
        if item["capability"] not in {match[k]["capability"] for k in ids}:
            raise ValueError("Include the project that supports this product area")
        item["from"] = ids
        if "example" in idea or "evidence" in idea:
            item.update(example=issue.prose(idea, "example", 280), evidence=evidence(run, idea))
        out["opportunities"].append(item)
    fieldwork.check_fields(raw, out)
    return out


def html(root, run, story, lang, theme):
    if lang not in ("en", "zh"):
        raise ValueError("Use en or zh")
    return render(run, story, lang, detect_brand(root) if theme == "auto" else None)


def check_paths(root, output):
    base = folder(root)
    if any(p.is_symlink() or not p.resolve().is_relative_to(root.resolve())
           for p in (base, base / "runs", base / "index")):
        raise ValueError("Keep the local archive inside the project")
    if output.resolve().is_relative_to(base.resolve()):
        raise ValueError("Keep the report outside the private archive")
    return base


def publish(root, work, draft, output, lang, theme, priors=()):
    if not root.is_dir() or work.resolve().is_relative_to(root.resolve()):
        raise ValueError("Keep research scratch files outside the target workspace")
    base = check_paths(root, output)
    run = fieldwork.read(work / "run.json")
    raw = fieldwork.read(draft)
    story = validate(run, raw)
    ident = run["run_id"]
    page = html(root, run, story, lang, theme)
    base.mkdir(parents=True, exist_ok=True)
    dest = base / "runs" / (ident + ".json")
    lock = base / "publishing.lock"
    lock.touch(exist_ok=False)
    try:
        if dest.exists():
            raise ValueError("Already published. Replay with --mode strategy --run")
        count = novelty.check(root, story, priors)
        entry = dict(run=run, brief=raw, language=lang)
        entry["fingerprint"] = digest(entry)
        atomic_write(dest, fieldwork.dump(entry))
        atomic_write(base / "index" / (ident + ".json"), fieldwork.dump(novelty.index_issue(story)))
        atomic_write(output, page)
        atomic_write(base / "latest", ident)
    finally:
        lock.unlink()
    print(f"[alphadiff] Product brief {ident} · {count} historical records checked for repeats")
    return output


def replay(root, ident, output, theme):
    check_paths(root, output)
    ident = ident or latest_id(root)
    if not valid_run_id(ident):
        raise ValueError("Choose a published product brief")
    entry = fieldwork.read(folder(root) / "runs" / (ident + ".json"))
    stamp = entry.pop("fingerprint", None)
    if digest(entry) != stamp or entry["run"]["run_id"] != ident:
        raise ValueError("Changed strategy archive")
    story = validate(entry["run"], entry["brief"])
    atomic_write(output, html(root, entry["run"], story, entry["language"], theme))
    return output
