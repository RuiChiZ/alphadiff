"""Add a local, independently labeled application to a frozen external report."""
from __future__ import annotations

import datetime as dt
import re

if __package__:
    from . import fieldwork, novelty, issue
    from .history import atomic_write, valid_run_id
    from .render_issue import render
    from .report_theme import detect_brand
else:
    import fieldwork, novelty, issue
    from history import atomic_write, valid_run_id
    from render_issue import render
    from report_theme import detect_brand


def folder(root):
    return root / ".alphadiff/fieldwork"


def latest_id(root):
    path = folder(root) / "latest"
    if not path.exists():
        return ""
    ident = path.read_text(encoding="utf-8").strip()
    if not valid_run_id(ident):
        raise ValueError("Invalid fieldwork pointer")
    return ident


def strings(data):
    if isinstance(data, str):
        yield data
    elif isinstance(data, list):
        for item in data:
            yield from strings(item)
    elif isinstance(data, dict):
        for value in data.values():
            yield from strings(value)


def mentions_project(name, story):
    # Catch obvious target-led drafts, including unsegmented Chinese headlines.
    if re.search(r"[一-鿿]", name):
        return len(name) >= 2 and any(name in value for value in strings(story))
    pattern = re.compile(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", re.I)
    return len(name) >= 3 and any(pattern.search(value) for value in strings(story))


def sample_case(raw, sources, packet):
    """A second, later source set can test the transfer without changing the public story."""
    fieldwork.check_snapshot(sources)
    if (not isinstance(raw, dict) or set(raw) != {"run_id", "title", "intro", "finding", "limit", "demo"}
            or raw["run_id"] != sources.get("run_id")):
        raise ValueError("Match the worked case to its own public source collection")
    sealed = dt.datetime.fromisoformat(packet["sealed_at"]).strftime("%Y%m%dT%H%M%S%fZ")
    if raw["run_id"] <= sealed:
        raise ValueError("Collect project examples after sealing the independent report")
    sample = {key: issue.prose(raw, key, size) for key, size in
              (("title", 110), ("intro", 270), ("finding", 250), ("limit", 300))}
    demo = issue.demo(raw["demo"])
    for option, item in zip(demo["options"], raw["demo"]["options"]):
        refs = []
        for ref in issue.group(item, "evidence", 1, 3):
            key = issue.prose(ref, "source", 125)
            refs.append(issue.evidence(sources, key.split("/")[0], ref))
        option["evidence"] = refs
    fieldwork.check_fields(raw["demo"], demo)
    sample.update(demo=demo, sources=sources["sources"])
    return sample


def project_link(data, packet, story, sources=None):
    allowed = {"fingerprint", "profile", "application"}
    if sources is not None:
        allowed.add("sample")
    if set(data) != allowed or data["fingerprint"] != packet["fingerprint"]:
        raise ValueError("Reference the exact sealed report and supply only a profile and an application")
    profile = data["profile"]
    if not isinstance(profile, dict) or set(profile) != {"name", "audience", "job", "capability", "basis"}:
        raise ValueError("Use only product facts and their provenance")
    facts = {k: issue.prose(profile, k, 65 if k == "name" else 200) for k in profile}
    if mentions_project(facts["name"], story):
        raise ValueError("Project name in the external issue. Start a fresh exploration.")
    if any(re.search(r"Traceback \(|(?:^|\s)(?:DEBUG|ERROR)\s|\b(?:TAPD|BUG)[-# ]?\d+|"
                     r"(?:调试日志|调用栈|技术债|调试记录|待修复)|(?:/workspace/|\.py:\d+)", v, re.I)
           for v in strings(data)):
        raise ValueError("Remove debugging or task-tracking material from the connection")
    raw = data["application"]
    if not isinstance(raw, dict) or set(raw) != {"from", "title", "fit", "trial", "demo", "limit"}:
        raise ValueError("Only the project application can be added")
    refs = issue.group(raw, "from", 2, len(story["cases"]))
    products = {case["product"] for case in story["cases"]}
    if not all(isinstance(p, str) and p in products for p in refs) or len(set(refs)) != len(refs):
        raise ValueError("Link distinct products from this standalone issue")
    app = issue.application(raw)
    fieldwork.check_fields(raw["demo"], app["demo"])
    app.update({"from": refs, "limit": issue.prose(raw, "limit", 250), "basis": facts["basis"]})
    if sources is not None:
        app["sample"] = sample_case(data["sample"], sources, packet)
    return facts, app


def paired_html(root, packet, snapshot, story, link, theme, sources=None):
    profile, app = project_link(link, packet, story, sources)
    # The external object stays unchanged. Branding is opt-in in isolated mode.
    brand = detect_brand(root) if theme == "auto" else None
    return render(dict(snapshot, project=profile["name"]), dict(story, application=app),
                  packet["language"], brand, theme)


def publish(root, work, connection, output, theme="optiver", priors=(), sample_sources=None):
    if (not root.is_dir() or work.resolve().is_relative_to(root.resolve())
            or (sample_sources and sample_sources.resolve().is_relative_to(root.resolve()))):
        raise ValueError("Keep fieldwork outside the project directory")
    if output.resolve().is_relative_to(work.resolve()):
        raise ValueError("Save the project edition outside the public research directory")
    packet = fieldwork.read(work / "sealed.json")
    snapshot, story = fieldwork.open_packet(packet)
    base = folder(root)
    ident = snapshot["run_id"]
    if any(path.is_symlink() or not path.resolve().is_relative_to(root.resolve())
           for path in (base, base / "runs", base / "index")):
        raise ValueError("Keep the local archive within this project")
    base.mkdir(parents=True, exist_ok=True)
    lock = base / "publishing.lock"
    lock.touch(exist_ok=False)
    try:
        if (base / "runs" / (ident + ".json")).exists():
            raise ValueError("This issue was published. Use --run to replay it.")
        link = fieldwork.read(connection)
        sources = fieldwork.read(sample_sources) if sample_sources else None
        html = paired_html(root, packet, snapshot, story, link, theme, sources)
        # Compare the proposed title too, without ever exposing a prior title to the writer.
        paired = dict(story, application=link["application"], sample=link.get("sample", {}))
        count = novelty.check(root, paired, priors)
        entry = {"packet": packet, "connection": link, "compared": count}
        if sources is not None:
            entry["sample_sources"] = sources
        atomic_write(output, html)
        atomic_write(base / "runs" / (ident + ".json"), fieldwork.dump(entry))
        atomic_write(base / "index" / (ident + ".json"), fieldwork.dump(novelty.index_issue(paired)))
        atomic_write(base / "latest", ident)
    finally:
        lock.unlink()
    print(f"[alphadiff] Sealed issue {ident} · {count} historical records checked only for repeats")
    return output


def replay(root, ident, output, theme):
    ident = ident or latest_id(root)
    if not valid_run_id(ident):
        raise ValueError("Choose a published fieldwork run")
    entry = fieldwork.read(folder(root) / "runs" / (ident + ".json"))
    packet = entry["packet"]
    snapshot, story = fieldwork.open_packet(packet)
    if snapshot["run_id"] != ident:
        raise ValueError("Fieldwork archive mismatch")
    html = paired_html(root, packet, snapshot, story, entry["connection"], theme, entry.get("sample_sources"))
    atomic_write(output, html)
    return output
