"""Read public GitHub repositories first. Never send local files or use authenticated private search."""
from __future__ import annotations

import json
from pathlib import PurePosixPath
import re
from urllib.parse import quote, urlencode, unquote, urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .product_context import TRACE, fields
    from .inspiration import group, prose
else:
    from product_context import TRACE, fields
    from inspiration import group, prose

REPO = re.compile(r"[a-zA-Z0-9][\w.-]*/[a-zA-Z0-9_][\w.-]*", re.ASCII)
LICENSES = set("0BSD Apache-2.0 AGPL-3.0 BSD-2-Clause BSD-3-Clause BSL-1.0 EPL-2.0 GPL-2.0 GPL-3.0 ISC "
               "LGPL-2.1 LGPL-3.0 MIT MIT-0 MPL-2.0 Unlicense Zlib".split())
CODE = set(".py .js .mjs .jsx .ts .tsx .rs .go .java .kt .swift .rb .php .cs .cpp .c .vue .svelte "
           ".scala .dart .ex .exs .r .lua .html .h .clj .sh .sql .ipynb .jl .astro .zig".split())


def api(path):
    req = Request("https://api.github.com/" + path, headers={
        "User-Agent":"AlphaDiff/0.8", "Accept":"application/vnd.github+json"})
    with urlopen(req, timeout=20) as response:
        return json.load(response)


def public(value, name):
    text = unquote(value).casefold()
    if (TRACE.search(text) or re.search(r"[\r\n@\\]|https?://|(?:repo|org|user|is|fork|archived):", text)
            or (len(name) >= 2 and re.search(r"(?<![a-z0-9])" + re.escape(name.casefold()) + r"(?![a-z0-9])", text))):
        raise ValueError("Use generic public search terms without the target or private identifiers")


def candidate(item):
    repo = item.get("full_name", "")
    license_id = (item.get("license") or {}).get("spdx_id")
    if (not REPO.fullmatch(repo) or item.get("private") is not False or item.get("archived")
            or item.get("disabled") or item.get("fork") or license_id not in LICENSES
            or repo.split("/")[1].lower().startswith("awesome-")):
        return None
    return {"repo": repo, "license": license_id, "stars": item.get("stargazers_count", 0),
            "description": (item.get("description") or "")[:260]}


def search(profile, plan, get=api):
    if not isinstance(plan, dict) or set(plan) - {"queries", "include"}:
        raise ValueError("Use queries and optional public GitHub seeds")
    probes, seeds = [], plan.get("include", [])
    for raw in group(plan, "queries", 1, 10):
        probe = fields(raw, area=70, query=140)
        if set(raw) != {"area", "query"} or probe["area"] not in profile["areas"]:
            raise ValueError("Tie each query to a mapped area")
        public(probe["query"], profile["name"])
        probes.append(probe)
    if len(set(p["query"].casefold() for p in probes)) != len(probes):
        raise ValueError("Use distinct searches")
    if len({p["area"] for p in probes}) < min(len(profile["areas"]), 2):
        raise ValueError("Search across product areas before choosing a feature")
    if not isinstance(seeds, list) or len(seeds) > 10:
        raise ValueError("Use up to ten public GitHub seeds")
    for repo in seeds:
        if not isinstance(repo, str) or not REPO.fullmatch(repo):
            raise ValueError("Use owner/repo for public GitHub seeds")
        public(repo, profile["name"])
    candidates = {}
    for p in probes:
        query = urlencode({"q": p["query"] + " archived:false fork:false is:public", "per_page":25})
        result = get("search/repositories?" + query)
        p["repos"] = []
        p["partial"] = bool(result.get("incomplete_results"))
        for item in result.get("items", []):
            row = candidate(item)
            if row:
                candidates[row["repo"]] = row
                p["repos"].append(row["repo"])
    for repo in seeds:
        if repo not in candidates:
            row = candidate(get("repos/" + repo))
            if row and row["repo"].lower() == repo.lower():
                candidates[row["repo"]] = row
    if not candidates:
        raise ValueError("No eligible GitHub projects. Broaden the public search")
    return dict(probes=probes, candidates=candidates)


def documents(item, candidates, get=api):
    name = prose(item, "repo", 150)
    if name not in candidates or not REPO.fullmatch(name):
        raise ValueError("Select a repository from this search")
    current = candidate(get("repos/" + name))
    if not current or current["repo"] != name:
        raise ValueError("Expected a public project with a recognized open-source license")
    sha = get("repos/" + name + "/commits/HEAD").get("sha", "")
    if not re.fullmatch("[a-f0-9]{40}", sha):
        raise ValueError("Unable to pin repository revision")
    docs, implementations = [], []
    for source in group(item, "sources", 2, 8):
        if not isinstance(source, dict) or set(source) - {"id","title","kind","path","lines"}:
            raise ValueError("Use paths inside the selected repository")
        path = prose(source, "path", 300)
        file = PurePosixPath(path)
        if file.is_absolute() or ".." in file.parts or "\\" in path or path != file.as_posix():
            raise ValueError("Expected a relative GitHub file path")
        kind = prose(source, "kind", 20)
        if kind == "implementation":
            if (file.suffix.lower() not in CODE or
                    re.search(r"(^|/)(readme|docs?|examples?|tests?|fixtures?|vendor|node_modules)([./_-]|$)", path, re.I)):
                raise ValueError("Cite a working implementation, not a document or fixture")
            implementations.append(source.get("id"))
            kind = "reference"
        elif kind != "screenshot" and (kind not in {"product", "readme", "reference", "help", "release", "example"}
                                       or file.suffix.lower() in CODE - {".html"}):
            raise ValueError("Choose a separate product document")
        suffix = source.get("lines", "")
        if not isinstance(suffix, str) or (suffix and not re.fullmatch(r"L[1-9]\d*(-L[1-9]\d*)?", suffix)):
            raise ValueError("Use GitHub line links such as L10-L20")
        url = f"https://raw.githubusercontent.com/{name}/{sha}/{quote(path)}"
        docs.append(dict(id=prose(source, "id", 61), kind=kind, title=prose(source, "title", 100),
                         url=url + ("#" + suffix if suffix else "")))
    if not implementations or len(implementations) == len(docs):
        raise ValueError("Read both the implementation and its product documentation")
    return docs, dict(repo=name, license=current["license"], sha=sha, implementations=implementations)


def check_lines(doc, quote_text):
    """The visible GitHub link must point to the cited text."""
    loc = urlsplit(doc["url"]).fragment
    if not loc:
        return
    first, _, last = loc.partition("-")
    start, end = int(first[1:]), int((last or first)[1:])
    lines = doc["text"].splitlines()
    excerpt = " ".join(" ".join(lines[start - 1:end]).split())
    if end > len(lines) or " ".join(quote_text.split()) not in excerpt:
        raise ValueError("Quote does not match the linked GitHub lines")
