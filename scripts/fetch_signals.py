#!/usr/bin/env python3
"""Collect comparable GitHub, Gitee and Hacker News observations for alphadiff."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from state_parser import (  # noqa: E402
    infer_repo_from_url,
    load_watchlist,
    save_watchlist,
)

from review import affected_decisions
from history import atomic_write, compare, digest, persist, read_latest

USER_AGENT = "alphadiff/0.8 (+https://github.com/RuiChiZ/alphadiff)"

DEPENDENCY_MANIFESTS = [
    "package.json",
    "pyproject.toml",
    "Cargo.toml",
    "go.mod",
    "requirements.txt",
    "pom.xml",
]

NOISE_PATTERNS = [
    re.compile(r"^(chore|style|lint|ci|build|docs|format|formatting|refactor\(style\))(\(.+\))?:", re.I),
    re.compile(r"^merge (pull request|branch|remote-tracking branch)", re.I),
    re.compile(r"^bump\s+\S+\s+from\s+\d", re.I),
    re.compile(r"^(fix|update)\s+(typo|typos|readme|changelog|license|formatting)\b", re.I),
    re.compile(r"^release\s+v?\d+\.\d+\.\d+\s*$", re.I),
]


def is_noise_commit(message: str) -> bool:
    first_line = (message or "").splitlines()[0].strip() if message else ""
    if not first_line:
        return True
    return any(p.search(first_line) for p in NOISE_PATTERNS)


def _try_gh_cli_token() -> str:
    try:
        res = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def _http_get_json(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json",
                                               **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.load(resp), None
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code}"
    except (OSError, ValueError) as exc:
        # Do not persist URLs, response bodies or credentials in error fields.
        return None, type(exc).__name__


def _clean_excerpt(text: str, max_chars: int = 900) -> str:
    if not text:
        return ""
    # Collapse excessive blank lines & strip HTML comments
    cleaned = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    cleaned = cleaned.replace("\r\n", "\n").strip()
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned[:max_chars]


def _extract_dependencies_from_manifest(filename: str, content: str) -> list[str]:
    deps: list[str] = []
    if not content:
        return deps
    low = filename.lower()
    if low == "package.json":
        try:
            obj = json.loads(content)
            for key in ("dependencies", "devDependencies", "peerDependencies"):
                block = obj.get(key)
                if isinstance(block, dict):
                    for k, v in list(block.items())[:25]:
                        deps.append(f"{k}@{v}")
        except Exception:
            pass
    elif low == "pyproject.toml":
        for m in re.finditer(r'^\s*"([A-Za-z0-9_.\-\[\]]+(?:[<>=!~][^"]*)?)"', content, re.M):
            deps.append(m.group(1))
        if not deps:
            for m in re.finditer(r"^([A-Za-z0-9_\-]+)\s*=\s*[\"'{]", content, re.M):
                name = m.group(1)
                if name not in ("name", "version", "description", "readme", "license", "python", "requires-python"):
                    deps.append(name)
    elif low == "requirements.txt":
        for line in content.splitlines():
            s = line.strip()
            if s and not s.startswith("#") and not s.startswith("-"):
                deps.append(s)
    elif low == "go.mod":
        for m in re.finditer(r"^\s*([a-zA-Z0-9.\-/]+\s+v[0-9][^\s]*)", content, re.M):
            deps.append(m.group(1).strip())
    elif low == "cargo.toml":
        in_deps = False
        for line in content.splitlines():
            s = line.strip()
            if s.startswith("["):
                in_deps = "dependencies" in s.lower()
                continue
            if in_deps and "=" in s and not s.startswith("#"):
                deps.append(s.split("=", 1)[0].strip())
    elif low == "pom.xml":
        for m in re.finditer(r"<artifactId>([^<]+)</artifactId>", content):
            deps.append(m.group(1).strip())
    # Deduplicate preserving order
    seen: set[str] = set()
    uniq: list[str] = []
    for d in deps:
        if d not in seen:
            seen.add(d)
            uniq.append(d)
    return uniq[:30]


def _since_iso_timestamp(since_date: str) -> str:
    if not since_date:
        d = dt.date.today() - dt.timedelta(days=90)
        return f"{d.isoformat()}T00:00:00Z"
    if "T" in since_date:
        return since_date
    return f"{since_date}T00:00:00Z"


def _since_unix(since_date: str) -> int:
    try:
        d = dt.date.fromisoformat(since_date[:10])
    except Exception:
        d = dt.date.today() - dt.timedelta(days=90)
    return int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp())


# ---------------------------------------------------------------------------
# Local Project Self-Scan (Anchors analysis against YOUR actual repo)
# ---------------------------------------------------------------------------

def scan_local_project(project_root: Path) -> dict[str, Any]:
    ignore_dirs = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", ".alphadiff"}
    top_entries: list[dict[str, str]] = []
    if project_root.exists():
        for entry in sorted(project_root.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if entry.name in ignore_dirs or entry.name.startswith("alphadiff-report."):
                continue
            top_entries.append({"name": entry.name, "type": "dir" if entry.is_dir() else "file"})

    readme_excerpt = ""
    for candidate in ("README.md", "README.zh-CN.md", "readme.md"):
        p = project_root / candidate
        if p.exists():
            readme_excerpt = _clean_excerpt(p.read_text(encoding="utf-8", errors="replace"), 3000)
            break

    manifests: dict[str, list[str]] = {}
    for mf in DEPENDENCY_MANIFESTS:
        p = project_root / mf
        if p.exists():
            raw = p.read_text(encoding="utf-8", errors="replace")
            manifests[mf] = _extract_dependencies_from_manifest(mf, raw)

    return {
        "name": project_root.name,
        "path": str(project_root),
        "top_level_tree": top_entries[:40],
        "readme_excerpt": readme_excerpt,
        "manifests": manifests,
    }


# ---------------------------------------------------------------------------
# Shared public-forge normalization. Only trusted forge hosts receive environment tokens.


class CollectionError(Exception):
    pass


def _forge(target, since_date, platform, token, max_commits, deep, tracked, paginate):
    repo = target.get("repo") or infer_repo_from_url(target.get("url", ""))
    github = platform == "github"
    origin = "https://github.com" if github else "https://gitee.com"
    public = "https://api.github.com" if github else origin + "/api/v5"
    api = (target.get("api_base") or public).rstrip("/")
    url = f"{origin}/{repo}"
    base = "/repos/" + repo
    result = {
        "name": target.get("name") or repo, "platform": platform, "repo": repo,
        "url": url, "category": target.get("category", ""), "since": since_date,
        "meta": {}, "readme_excerpt": "", "top_level_tree": [], "tech_stack": {},
        "commits": [], "noise_commits_filtered": 0, "dependency_changes": [],
        "issues": [], "pulls": [], "releases": [], "hn_threads": [],
        "warnings": [], "manifests": {}, "limits": [],
    }

    def get(path, params=None, *, kind=dict, optional=False):
        query = dict(params or {})
        headers = {}
        if token and api == public:
            if github:
                headers["Authorization"] = "Bearer " + token
            else:
                query["access_token"] = token
        endpoint = api + path + ("?" + urllib.parse.urlencode(query) if query else "")
        data, error = _http_get_json(endpoint, headers)
        if optional and error == "HTTP 404":
            return None
        if error or not isinstance(data, kind):
            raise CollectionError(f"{path}: {error or 'invalid response'}")
        return data

    def content(path):
        file = get(base + path, optional=True)
        if file is None:
            return "", ""
        raw = base64.b64decode(file["content"]).decode("utf-8", errors="replace")
        return raw, file.get("html_url") or url

    def issue(item, pull=False):
        number = str(item["number"])
        state = item["state"]
        body = item.get("body") or ""
        count = item.get("comments") or 0
        info = {
            "number": item["number"], "title": item["title"], "state": state,
            "body_excerpt": _clean_excerpt(body, 4000), "body_hash": digest(body),
            "comments": count, "upvotes": (item.get("reactions") or {}).get("+1", 0),
            "labels": [x["name"] for x in item.get("labels") or []],
            "created_at": item.get("created_at"), "updated_at": item.get("updated_at"),
            "url": item.get("html_url") or f"{url}/issues/{number}", "top_comments": [],
        }
        if deep and not pull:
            comments = []
            if count:
                # Fetch the tail, not the first comments of a years-old discussion.
                page = (count - 1) // 100 + 1
                comments = get(base + f"/issues/{number}/comments",
                               {"per_page": 100, "page": page}, kind=list)
            info["top_comments"] = [
                {"author": (c.get("user") or {}).get("login", ""),
                 "upvotes": (c.get("reactions") or {}).get("+1", 0),
                 "url": c.get("html_url"), "excerpt": _clean_excerpt(c.get("body") or "", 1200)}
                for c in comments[-5:]]
            info["comment_hash"] = digest([(c.get("id"), c.get("body")) for c in comments[-5:]])
        return info

    try:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise CollectionError("Expected owner/repository")
        meta = get(base)
        license_info = meta.get("license") or ""
        result["meta"] = {
            "description": meta.get("description") or "", "stars": meta["stargazers_count"],
            "forks": meta.get("forks_count", 0), "open_issues": meta.get("open_issues_count"),
            "homepage": meta.get("homepage"), "language": meta.get("language"),
            "topics": meta.get("topics") or [], "default_branch": meta.get("default_branch"),
            "license": license_info.get("spdx_id") if isinstance(license_info, dict) else license_info,
            "pushed_at": meta.get("pushed_at"),
        }
        if deep:
            readme, link = content("/readme")
            result.update(readme_excerpt=_clean_excerpt(readme, 32000),
                          readme_url=link, readme_hash=digest(readme))
            tree = get(base + ("/contents" if github else "/contents/"), kind=list)
            result["top_level_tree"] = [{"name": x["name"], "type": x.get("type")} for x in tree[:60]]
            for name in DEPENDENCY_MANIFESTS:
                if not any(x["name"] == name for x in tree):
                    continue
                raw, link = content("/contents/" + name)
                if not link:
                    raise CollectionError(f"Missing listed manifest {name}")
                result["manifests"][name] = {"hash": digest(raw), "excerpt": raw[:8000], "url": link}
                result["tech_stack"][name] = _extract_dependencies_from_manifest(name, raw)

        since = _since_iso_timestamp(since_date)
        page_size = 100 if paginate else max_commits
        for page in range(1, 11):
            commits = get(base + "/commits", {"since": since, "per_page": page_size,
                                              "page": page}, kind=list)
            for c in commits:
                message = c["commit"].get("message") or ""
                if is_noise_commit(message):
                    result["noise_commits_filtered"] += 1
                    continue
                author = c["commit"].get("author") or {}
                result["commits"].append({
                    "sha": c["sha"], "message": message.splitlines()[0].strip(),
                    "author": author.get("name"), "date": author.get("date"),
                    "url": c.get("html_url") or f"{url}/commit/{c['sha']}"})
            if len(commits) < page_size:
                break
            if not paginate:
                result["limits"].append(f"commit sample capped at {page_size}")
                break
        else:
            raise CollectionError("commit pagination limit reached")

        if github:
            hits = get("/search/issues", {"q": f"repo:{repo} is:issue is:open",
                                          "sort": "reactions-+1", "order": "desc", "per_page": 8})
            if hits.get("incomplete_results"):
                raise CollectionError("incomplete issue search")
            issues = hits["items"]
            if not isinstance(issues, list):
                raise CollectionError("Invalid issue search results")
        else:
            params = {"state": "open", "sort": "updated", "direction": "desc", "per_page": 8}
            issues = get(base + "/issues", params, kind=list)
            result["pulls"] = [issue(x, True) for x in get(base + "/pulls", params, kind=list)]
        by_number = {str(x["number"]): x for x in issues}
        pinned = [n.strip() for n in target.get("issues", "").split(",") if n.strip()]
        # A thread leaving the open-issue ranking may have closed, or just lost rank.
        for number in dict.fromkeys([*pinned, *tracked]):
            if not re.fullmatch(r"[A-Za-z0-9]+", number):
                raise CollectionError("Invalid issue number")
            if number not in by_number:
                detail = get(base + "/issues/" + number)
                if str(detail["number"]) != number:
                    raise CollectionError("Issue number mismatch")
                by_number[number] = detail
        result["issues"] = [issue(x) for x in by_number.values()]

        for r in get(base + "/releases", {"per_page": 12}, kind=list):
            if r.get("draft"):
                continue
            published = r.get("published_at") or r.get("created_at") or ""
            tag = r["tag_name"]
            body = r.get("body") or ""
            result["releases"].append({
                "tag": tag, "name": r.get("name") or tag, "published_at": published,
                "url": r.get("html_url") or f"{url}/releases/tag/{tag}",
                "excerpt": _clean_excerpt(body, 6000), "body_hash": digest(body)})
    except (CollectionError, KeyError, ValueError, TypeError, AttributeError) as exc:
        result["warnings"].append(str(exc) if isinstance(exc, CollectionError)
                                  else f"invalid {platform} response ({type(exc).__name__})")
    return result


def fetch_github_target(target, since_date, github_token="", max_commits=25, deep=True,
                        tracked=(), paginate=False):
    return _forge(target, since_date, "github", github_token, max_commits, deep, tracked, paginate)


def fetch_gitee_target(target, since_date, gitee_token="", max_commits=25, deep=True,
                       tracked=(), paginate=False):
    return _forge(target, since_date, "gitee", gitee_token, max_commits, deep, tracked, paginate)


def fetch_hn_threads(query_term: str, since_date: str, limit: int = 4) -> list[dict]:
    """Story metadata only. A transport failure must never mean zero matches."""
    query = urllib.parse.urlencode({
        "query": query_term, "tags": "story", "hitsPerPage": limit,
        "numericFilters": f"created_at_i>{_since_unix(since_date)},points>15",
    })
    data, err = _http_get_json(f"https://hn.algolia.com/api/v1/search?{query}", timeout=10)
    if err or not isinstance(data, dict) or not isinstance(data.get("hits"), list):
        raise CollectionError(err or "Invalid HN response")
    if not all(isinstance(h, dict) and isinstance(h.get("title"), str)
               and str(h.get("objectID", "")).isdigit() for h in data["hits"]):
        raise CollectionError("Invalid HN story")
    return [{"title": h["title"], "points": h.get("points", 0),
             "comments": h.get("num_comments", 0), "date": h.get("created_at"),
             "url": f"https://news.ycombinator.com/item?id={h['objectID']}"}
            for h in data["hits"]]


def collect_project_signals(project_root: Path, since_override="", include_hn=True,
                            update_cursor=False, deep=True, scan_local_only=False) -> dict:
    local = scan_local_project(project_root)
    if scan_local_only:
        atomic_write(project_root / ".alphadiff/local_profile.json",
                     json.dumps(local, ensure_ascii=False, indent=2))
        return {"local_project": local, "targets": []}

    wl = load_watchlist(project_root)
    if not wl["targets"]:
        raise ValueError("Add at least one repository to watchlist.yaml")
    previous = read_latest(project_root)
    prior = previous.get("sources", {})
    now = dt.datetime.now(dt.timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%S%fZ")
    today = now.date().isoformat()
    default = wl.get("last_checked") or (now.date() - dt.timedelta(days=90)).isoformat()
    github_token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or _try_gh_cli_token()
    gitee_token = os.getenv("GITEE_TOKEN", "")
    payload = {
        "schema_version": "0.4", "run_id": run_id, "previous_run": previous.get("run_id"),
        "project": wl["project"].get("name") or project_root.name, "fetched_at": now.isoformat(),
        "date": today, "default_since": since_override or default, "local_project": local,
        "targets": [], "sources": {}, "summary": dict(baseline=0, new=0, changed=0,
                                                        unchanged=0, failed=0, skipped=0),
    }
    sources = payload["sources"]
    for target in wl["targets"]:
        platform = target["platform"]
        repo = target["repo"]
        key = f"{platform}:{repo.lower()}"
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValueError(f"Invalid repository name: {repo}")
        if key in sources:
            raise ValueError(f"Duplicate target: {key}")
        hn_key = "hn:" + key
        old = prior.get(key, {})
        since = since_override or target.get("last_checked") or default
        dt.date.fromisoformat(since)
        # Follow recently ranked issues after they drop out. Explicit pins always win.
        tracked = old.get("tracked", [])
        fetch, token = ((fetch_github_target, github_token) if platform == "github"
                        else (fetch_gitee_target, gitee_token))
        row = fetch(target, since, token, deep=deep, tracked=tracked, paginate=update_cursor)
        row.update(key=key, hn_key=hn_key)
        error = "; ".join(row["warnings"])
        sources[key] = compare(key, old, row, run_id, error=error)
        if not error:
            current = [str(i["number"]) for i in row["issues"]]
            sources[key]["tracked"] = list(dict.fromkeys(current + tracked))[:24]
        hn_old = prior.get(hn_key, {})
        hn_start = target.get("hn_checked") or target.get("last_checked") or default
        hn_since = since_override or hn_start
        hn_error = ""
        if include_hn:
            try:
                row["hn_threads"] = fetch_hn_threads(row["name"], hn_since)
            except CollectionError as exc:
                hn_error = str(exc)
                row["warnings"].append("HN: " + hn_error)
        row["hn_since"] = hn_since
        sources[hn_key] = compare(hn_key, hn_old, row, run_id, hn=True, error=hn_error,
                                  skipped=not include_hn)
        payload["targets"].append(row)
        if update_cursor:
            # Pin independent dates before changing the shared default. Use the
            # start day (inclusive) so a write during collection isn't skipped.
            if not error:
                target["last_checked"] = today
            if not target.get("hn_checked") and not error:
                target["hn_checked"] = hn_start
            if include_hn and not hn_error:
                target["hn_checked"] = today

    summary = payload["summary"]
    for source in sources.values():
        if source["status"] != "ok":
            summary[source["status"]] += 1
        summary["unchanged"] += source["unchanged"]
        for event in source["events"]:
            summary[event["type"]] += 1

    payload["recheck"] = affected_decisions(project_root, payload)
    persist(project_root, payload)
    if update_cursor and any(s["status"] == "ok" for s in sources.values()):
        if all(s["status"] == "ok" for k, s in sources.items() if not k.startswith("hn:")):
            wl["last_checked"] = today
        save_watchlist(project_root, wl)
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--since", default="", help="Override start date (YYYY-MM-DD)")
    parser.add_argument("--no-hn", action="store_true", help="Skip Hacker News")
    parser.add_argument("--shallow", action="store_true", help="Skip README, tree, manifests and comments")
    parser.add_argument("--scan-local-only", action="store_true", help="Offline, no history changes")
    parser.add_argument("--update-cursor", action="store_true", help="Advance successful sources only")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        payload = collect_project_signals(args.project.resolve(), args.since, not args.no_hn,
                                          args.update_cursor, not args.shallow, args.scan_local_only)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif args.scan_local_only:
        print("Scanned", payload["local_project"]["name"])
    else:
        print(payload["run_id"], payload["summary"])
        for flag in payload["recheck"]:
            print("Recheck", flag["decision"], flag["source"])
        for key, source in payload["sources"].items():
            print(key, source["status"], source["error"] or f"{source['observed']} observed")
            for event in source["events"]:
                print(f"  {event['type']:8} {event['id']}  {event['title'][:90]}")
    return 1 if payload.get("summary", {}).get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
