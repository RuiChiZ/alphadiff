#!/usr/bin/env python3
"""Find direct alternatives and products that solve a similar user problem elsewhere."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

if __package__:
    from .fetch_signals import _http_get_json, _try_gh_cli_token
    from .review import safe_url
    from .history import atomic_write, digest, valid_run_id
else:
    from fetch_signals import _http_get_json, _try_gh_cli_token
    from review import safe_url
    from history import atomic_write, digest, valid_run_id

# Only these public phrases and explicitly supplied public searches leave the machine.
# The local text is used to rank patterns, never interpolated into a request.
MARKETS = [
    (r"投研|研报|财报|equity research|investment research|earnings report", '"investment research" workspace'),
    (r"竞品|产品发现|product discovery|product research|competitive intelligence", '"competitive intelligence"'),
    (r"笔记|知识库|knowledge base|note.taking", '"knowledge management" notes'),
    (r"学习|教育|education|course|learning platform", '"learning platform"'),
    (r"购物|电商|ecommerce|e-commerce", '"ecommerce" storefront'),
    (r"协作|项目管理|project management|team collaboration", '"project management" collaboration'),
    (r"设计|design tool|prototyp", '"design tool" prototyping'),
    (r"工作流|自动化|workflow automation", '"workflow automation"'),
    (r"写作|writing|editing", '"writing assistant"'),
    (r"developer|coding|开发者", '"developer productivity"'),
]

# key, situation, public search, transfer question (zh / en)
PATTERNS = [
    ("monitoring", r"期限|错过|按时|承诺|逾期|deadline|missing|overdue", '"cron" monitoring',
     "本该出现的东西没出现，用户什么时候需要知道？",
     "When would someone want to hear that an expected event did not happen?"),
    ("evidence", r"独立|偏见|证据|分歧|盲审|bias|evidence|disagree", '"blind" "systematic reviews"',
     "先各自判断，只把有分歧的部分交给用户，能省掉多少阅读？",
     "What if reviewers worked independently and only disagreements needed attention?"),
    ("publishing", r"变化|变动|对比|更新|文档|diff|changes|compare|updates", '"website change detection"',
     "能否只订阅文档里影响决定的那句话？",
     "Could someone subscribe to just the sentence that affects a decision?"),
    ("learning", r"复盘|记住|遗忘|回顾|追踪|remember|retain|review", '"spaced repetition" flashcards',
     "哪些内容值得在下次需要它之前重新出现？",
     "Which saved items deserve to resurface just before they are needed?"),
    ("forecasting", r"判断|预测|置信|校准|confidence|judgment|prediction", '"calibration" forecasting predictions',
     "先封存当时的理由，结果揭晓时能学到什么？",
     "What could users learn from revisiting their original reasoning after an outcome?"),
    ("travel", r"规划|行程|计划|安排|plan|schedule|itinerary", '"trip planner" itinerary',
     "用户改变一个约束后，哪些安排应该跟着调整？",
     "When one constraint changes, which parts of a plan should adapt?"),
    ("music", r"发现|探索|推荐|兴趣|discover|recommend|personaliz", '"music discovery" playlist',
     "用户已经选中了一个例子，下一条能否带来意外又相关的发现？",
     "How could a familiar choice lead to something unexpected but relevant?"),
    ("news", r"摘要|噪音|筛选|订阅|feed|noise|newsletter|digest", '"rss reader" filters',
     "能否让用户指定不想再看到什么？",
     "Can readers teach the product what to stop showing them?"),
    ("drawing", r"共创|协作|讨论|团队|collaborat|team|brainstorm", '"collaborative whiteboard"',
     "把讨论放到具体对象旁边，哪些沟通步骤可以省掉？",
     "What handoffs disappear when people discuss the artifact in place?"),
    ("commerce", r"选择|购买|成本|预算|cost|choice|budget|pricing", '"price tracker" notifications',
     "让用户提前说出什么条件下才值得行动，会改变提醒方式吗？",
     "What if users defined the threshold for action in advance?"),
]


def plan(brief, context="", *, breadth=4, offset=0):
    """Infer public probes locally, or use agent-written, deliberately public terms."""
    text = " ".join(str(brief.get(k, "")) for k in ("job", "audience", "strength")) + " " + context
    direct = brief.get("public_queries", [q for rx, q in MARKETS if re.search(rx, text, re.I)][:1])
    if not isinstance(direct, list) or not 1 <= len(direct) <= 3:
        raise ValueError("Supply 1–3 generic public_queries in the product brief")
    probes = [{"area": "direct", "query": q, "kind": "direct"} for q in direct]
    extra = brief.get("analogies", [])
    if not isinstance(extra, list) or len(extra) > breadth:
        raise ValueError("analogies must be a list within the requested breadth")
    for item in extra:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                 for k in ("area", "query", "question")):
            raise ValueError("Each analogy needs area, query and question")
        probes.append({"kind": "cross", "area": item["area"], "query": item["query"],
                       "question": {"zh": item["question"], "en": item["question"]}})
    ranked = sorted(PATTERNS, key=lambda p: -len(set(re.findall(p[1], text, re.I))))
    for key, _, query, zh, en in ranked[offset:] + ranked[:offset]:
        if len(probes) >= len(direct) + breadth:
            break
        if not any(x["area"] == key or x["query"] == query for x in probes):
            probes.append({"area": key, "query": query, "kind": "cross",
                           "question": {"zh": zh, "en": en}})
    queries = set()
    fields = set()
    for probe in probes:
        q = probe["query"]
        if not isinstance(q, str) or not q.strip() or len(q) > 150 or "\n" in q or "\r" in q:
            raise ValueError("Public query must be 1–150 characters on one line")
        key = " ".join(q.lower().split())
        area = probe["area"].strip().lower()
        if key in queries or (probe["kind"] == "cross" and area in fields):
            raise ValueError("Use distinct searches and analogy fields")
        queries.add(key)
        fields.add(area)
    return probes


def github_client():
    token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or _try_gh_cli_token()
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = "Bearer " + token

    def get(path):
        return _http_get_json("https://api.github.com/" + path, headers)
    return get


def readme(get, repo):
    raw, err = get("repos/" + repo + "/readme")
    if err:
        return None, err
    try:
        text = base64.b64decode(raw["content"]).decode("utf-8", errors="replace")
        if not text.strip():
            raise ValueError
        return {"text": text[:60000], "blob": raw["sha"],
                "url": f"https://github.com/{repo}#readme"}, None
    except (KeyError, TypeError, ValueError):
        return None, "unreadable README"


def search(probes, get, catalog, per_search, expand=False):
    """Reserve a reading budget for each field, regardless of the size of other fields."""
    products = {}
    seen = set()
    for probe in probes:
        params = urlencode({"q": probe["query"] + " archived:false fork:false is:public",
                            "sort": "stars", "per_page": 12})
        data, err = get("search/repositories?" + params)
        probe.update(candidates=[], selected=[], warnings=[])
        if err or not isinstance(data, dict) or not isinstance(data.get("items"), list):
            probe["warnings"].append(err or "invalid search response")
            continue
        if data.get("incomplete_results"):
            probe["warnings"].append("incomplete search")
        for item in data["items"][:12]:
            if not isinstance(item, dict) or not isinstance(item.get("full_name"), str):
                continue
            repo = item.get("full_name", "")
            if (item.get("private") or item.get("archived") or item.get("fork")
                    or not re.fullmatch(r"[\w.-]+/[\w.-]+", repo)
                    or repo.split("/")[1].lower().startswith("awesome-")):
                continue
            probe["candidates"].append({"repo": repo, "description": str(item.get("description") or "")})
        # Recheck the leading result and spend remaining slots on unread products.
        # Expand gives every slot to an unread product when possible.
        candidates = [c for c in probe["candidates"] if c["repo"].lower() not in seen]
        keep = 0 if expand else 1
        candidates[keep:] = sorted(candidates[keep:], key=lambda c: c["repo"].lower() in catalog)
        for candidate in candidates:
            repo = candidate["repo"]
            key = repo.lower()
            if key in seen:
                continue
            doc, err = readme(get, repo)
            if err:
                probe["warnings"].append(f"{repo}: {err}")
                if len(probe["warnings"]) >= 3:
                    break
                continue
            seen.add(key)
            fingerprint = digest([candidate["description"], doc["blob"]])
            state = "first" if key not in catalog else "unchanged" if catalog[key] == fingerprint else "updated"
            products[key] = {**candidate, **doc, "kind": probe["kind"], "area": probe["area"],
                             "state": state, "fingerprint": fingerprint}
            probe["selected"].append(key)
            if len(probe["selected"]) >= per_search:
                break
    return products


def supplied_pages(pages):
    """Optional public excerpts captured by a person/agent, never fetched as arbitrary URLs."""
    if not isinstance(pages, list):
        raise ValueError("Expected a JSON array of product pages")
    result = {}
    for page in pages:
        keys = ("id", "url", "title", "area", "text", "kind")
        if not isinstance(page, dict) or not all(isinstance(page.get(k), str) and page[k].strip() for k in keys):
            raise ValueError(f"Each public page needs {keys}")
        key = "page:" + page["id"]
        if (not re.fullmatch(r"page:[a-z0-9-]+", key) or key in result or "?" in page["url"]
                or page["kind"] not in ("direct", "cross")):
            raise ValueError(f"Invalid product page: {key}")
        result[key] = {"repo": page["title"], "url": safe_url(page["url"]),
                       "area": page["area"], "kind": page["kind"], "supplied": True,
                       "text": page["text"][:60000], "description": page["title"],
                       "fingerprint": digest([page["url"], page["text"]])}
    return result


def folder(root):
    return root / ".alphadiff/discovery"


def load(root, run_id=None):
    base = folder(root)
    if run_id is None:
        if not (base / "latest").exists():
            return {}
        run_id = (base / "latest").read_text(encoding="utf-8").strip()
    if not valid_run_id(run_id):
        raise ValueError("Invalid discovery id")
    data = json.loads((base / "runs" / (run_id + ".json")).read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("run_id") != run_id or data.get("schema_version") != "0.5"
            or not isinstance(data.get("products"), dict) or not isinstance(data.get("catalog"), dict)):
        raise ValueError("Discovery snapshot mismatch")
    return data


def discover(root, brief, *, breadth=4, per_search=2, expand=False, get=None, pages=None):
    if not isinstance(brief, dict) or not 2 <= breadth <= 6 or not 1 <= per_search <= 3:
        raise ValueError("Expected a brief object, 2–6 fields and 1–3 products per search")
    for key in ("name", "audience", "job", "strength"):
        if key in brief and not isinstance(brief[key], str):
            raise ValueError(f"Expected text for {key}")
    previous = load(root)
    context = ""
    if not brief.get("job"):
        for name in ("README.md", "README.zh-CN.md"):
            if (root / name).is_file():
                context = (root / name).read_text(encoding="utf-8", errors="replace")[:8000]
                break
    offset = (previous.get("offset", 0) + (breadth if expand else 0)) % len(PATTERNS)
    probes = plan(brief, context, breadth=breadth, offset=offset)
    catalog = previous.get("catalog", {}).copy()
    additions = supplied_pages([] if pages is None else pages)
    products = search(probes, get or github_client(), catalog, per_search, expand)
    for key, page in additions.items():
        page["state"] = ("first" if key not in catalog else
                         "unchanged" if catalog[key] == page["fingerprint"] else "updated")
        products[key] = page
    catalog.update({k: v["fingerprint"] for k, v in products.items()})
    now = dt.datetime.now(dt.timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%S%fZ")
    snapshot = {"schema_version": "0.5", "run_id": run_id, "previous": previous.get("run_id"),
                "date": now.date().isoformat(), "project": brief.get("name") or root.name,
                "product": brief, "probes": probes, "products": products, "catalog": catalog,
                "offset": offset}
    base = folder(root)
    base.mkdir(parents=True, exist_ok=True)
    lock = base / "publishing.lock"
    lock.touch(exist_ok=False)
    try:
        if load(root).get("run_id") != snapshot["previous"]:
            raise ValueError("Another discovery finished first. Retry against the latest catalog.")
        atomic_write(base / "runs" / (run_id + ".json"), json.dumps(snapshot, ensure_ascii=False, indent=2))
        atomic_write(base / "latest", run_id)
    finally:
        lock.unlink()
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--brief", type=Path, help="Local JSON. Defaults to .alphadiff/product.json")
    parser.add_argument("--breadth", type=int, choices=range(2, 7), default=4)
    parser.add_argument("--per-search", type=int, choices=range(1, 4), default=2)
    parser.add_argument("--pages", type=Path, help="Agent-captured public website excerpts in JSON")
    parser.add_argument("--expand", action="store_true", help="Rotate into the next set of analogies")
    args = parser.parse_args()
    root = args.project.resolve()
    path = args.brief or root / ".alphadiff/product.json"
    try:
        if not root.is_dir():
            raise ValueError("Project directory does not exist")
        brief = json.loads(path.read_text(encoding="utf-8")) if args.brief or path.exists() else {}
        pages = json.loads(args.pages.read_text(encoding="utf-8")) if args.pages else None
        run = discover(root, brief, breadth=args.breadth, per_search=args.per_search,
                       expand=args.expand, pages=pages)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(folder(root) / "runs" / (run["run_id"] + ".json"))
    for p in run["probes"]:
        print(p["area"], "·", p["query"], "·", len(p["candidates"]), "candidates")
        for key in p["selected"]:
            print(" ", run["products"][key]["state"], key)
        for warning in p["warnings"]:
            print(" ", warning, file=sys.stderr)
    return int(not run["products"] or any(p["warnings"] for p in run["probes"]))


if __name__ == "__main__":
    raise SystemExit(main())
