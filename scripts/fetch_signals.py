#!/usr/bin/env python3
"""Dual-Forge High-Signal Collector for alphadiff (GitHub REST API + Gitee OpenAPI v5 + HN).

Zero third-party dependencies (Python 3 stdlib only).

Usage:
  python scripts/fetch_signals.py --project /path/to/flagship
  python scripts/fetch_signals.py --project . --since 2026-11-01 --update-cursor
  python scripts/fetch_signals.py --project . --no-hn --json

Environment variables (optional for public repos, required for private repos / higher rate limits):
  GITHUB_TOKEN or GH_TOKEN  — GitHub personal access / OAuth token
  GITEE_TOKEN               — Gitee personal access token (API v5 access_token)
"""

from __future__ import annotations

import argparse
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
    detect_platform,
    infer_repo_from_url,
    load_watchlist,
    save_watchlist,
    today_compact,
    today_iso,
)

USER_AGENT = "alphadiff-radar/0.2 (+https://github.com/ZyxxyzLeo/alphadiff)"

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


def _http_get_json(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> tuple[Any, str | None]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw), None
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", errors="replace")[:200]
        except Exception:
            pass
        return None, f"HTTP {e.code}: {e.reason} ({body.strip()})"
    except Exception as e:
        return None, str(e)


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
# GitHub REST API Collector
# ---------------------------------------------------------------------------

def fetch_github_target(
    target: dict[str, Any],
    since_date: str,
    github_token: str = "",
    max_commits: int = 30,
) -> dict[str, Any]:
    repo = target.get("repo") or infer_repo_from_url(target.get("url", ""))
    api_base = (target.get("api_base") or "https://api.github.com").rstrip("/")
    since_ts = _since_iso_timestamp(since_date)
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    warnings: list[str] = []
    result: dict[str, Any] = {
        "name": target.get("name") or repo,
        "platform": "github",
        "repo": repo,
        "url": target.get("url") or f"https://github.com/{repo}",
        "category": target.get("category", "direct-competitor"),
        "since": since_date,
        "meta": {},
        "commits": [],
        "noise_commits_filtered": 0,
        "dependency_changes": [],
        "issues": [],
        "pulls": [],
        "releases": [],
        "hn_threads": [],
        "warnings": warnings,
    }
    if not repo or "/" not in repo:
        warnings.append("Invalid GitHub repo slug (expected owner/repo).")
        return result

    # 1. Repo metadata
    meta_data, err = _http_get_json(f"{api_base}/repos/{repo}", headers)
    if err:
        warnings.append(f"repo meta: {err}")
    elif isinstance(meta_data, dict):
        result["meta"] = {
            "description": meta_data.get("description") or "",
            "stars": meta_data.get("stargazers_count", 0),
            "forks": meta_data.get("forks_count", 0),
            "open_issues": meta_data.get("open_issues_count", 0),
            "default_branch": meta_data.get("default_branch", "main"),
            "pushed_at": meta_data.get("pushed_at", ""),
            "language": meta_data.get("language") or "",
            "license": (meta_data.get("license") or {}).get("spdx_id", ""),
        }

    # 2. Commits since cursor
    q = urllib.parse.urlencode({"since": since_ts, "per_page": max_commits})
    commits_data, err = _http_get_json(f"{api_base}/repos/{repo}/commits?{q}", headers)
    if err:
        warnings.append(f"commits: {err}")
    elif isinstance(commits_data, list):
        for c in commits_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").splitlines()[0].strip()
            sha = c.get("sha", "")
            if is_noise_commit(msg):
                result["noise_commits_filtered"] += 1
                continue
            result["commits"].append({
                "sha": sha[:7],
                "message": msg,
                "author": (commit_obj.get("author") or {}).get("name", ""),
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://github.com/{repo}/commit/{sha}",
            })

    # 3. Dependency manifest shifts
    for manifest in DEPENDENCY_MANIFESTS:
        mq = urllib.parse.urlencode({"path": manifest, "since": since_ts, "per_page": 3})
        m_data, m_err = _http_get_json(f"{api_base}/repos/{repo}/commits?{mq}", headers)
        if m_err or not isinstance(m_data, list) or not m_data:
            continue
        for c in m_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").splitlines()[0].strip()
            sha = c.get("sha", "")
            result["dependency_changes"].append({
                "manifest": manifest,
                "sha": sha[:7],
                "message": msg,
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://github.com/{repo}/commit/{sha}",
            })

    # 4. Top Open Issues & PRs (sorted by comments)
    iq = urllib.parse.urlencode({"state": "open", "sort": "comments", "direction": "desc", "per_page": 12})
    issues_data, err = _http_get_json(f"{api_base}/repos/{repo}/issues?{iq}", headers)
    if err:
        warnings.append(f"issues: {err}")
    elif isinstance(issues_data, list):
        for it in issues_data:
            reactions = it.get("reactions") or {}
            entry = {
                "number": it.get("number"),
                "title": it.get("title", ""),
                "comments": it.get("comments", 0),
                "upvotes": reactions.get("+1", 0),
                "labels": [lb.get("name", "") for lb in (it.get("labels") or []) if isinstance(lb, dict)],
                "created_at": (it.get("created_at") or "")[:10],
                "updated_at": (it.get("updated_at") or "")[:10],
                "url": it.get("html_url", ""),
            }
            if "pull_request" in it:
                result["pulls"].append(entry)
            else:
                result["issues"].append(entry)
        result["issues"].sort(key=lambda x: (x["upvotes"], x["comments"]), reverse=True)

    # 5. Releases since cursor
    rel_data, err = _http_get_json(f"{api_base}/repos/{repo}/releases?per_page=8", headers)
    if err:
        warnings.append(f"releases: {err}")
    elif isinstance(rel_data, list):
        for r in rel_data:
            pub = (r.get("published_at") or r.get("created_at") or "")[:10]
            if since_date and pub and pub < since_date[:10]:
                continue
            body = (r.get("body") or "").strip()
            result["releases"].append({
                "tag": r.get("tag_name", ""),
                "name": r.get("name") or r.get("tag_name", ""),
                "published_at": pub,
                "url": r.get("html_url", ""),
                "excerpt": body[:280].replace("\r\n", "\n"),
            })

    return result


# ---------------------------------------------------------------------------
# Gitee OpenAPI v5 Collector
# ---------------------------------------------------------------------------

def fetch_gitee_target(
    target: dict[str, Any],
    since_date: str,
    gitee_token: str = "",
    max_commits: int = 30,
) -> dict[str, Any]:
    repo = target.get("repo") or infer_repo_from_url(target.get("url", ""))
    api_base = (target.get("api_base") or "https://gitee.com/api/v5").rstrip("/")
    since_ts = _since_iso_timestamp(since_date)

    def gitee_url(path: str, params: dict[str, Any] | None = None) -> str:
        p = dict(params or {})
        if gitee_token:
            p["access_token"] = gitee_token
        qs = urllib.parse.urlencode(p)
        return f"{api_base}{path}?{qs}" if qs else f"{api_base}{path}"

    warnings: list[str] = []
    result: dict[str, Any] = {
        "name": target.get("name") or repo,
        "platform": "gitee",
        "repo": repo,
        "url": target.get("url") or f"https://gitee.com/{repo}",
        "category": target.get("category", "direct-competitor"),
        "since": since_date,
        "meta": {},
        "commits": [],
        "noise_commits_filtered": 0,
        "dependency_changes": [],
        "issues": [],
        "pulls": [],
        "releases": [],
        "hn_threads": [],
        "warnings": warnings,
    }
    if not repo or "/" not in repo:
        warnings.append("Invalid Gitee repo slug (expected owner/repo).")
        return result

    # 1. Repo metadata
    meta_data, err = _http_get_json(gitee_url(f"/repos/{repo}"))
    if err:
        warnings.append(f"gitee repo meta: {err}")
    elif isinstance(meta_data, dict):
        result["meta"] = {
            "description": meta_data.get("description") or "",
            "stars": meta_data.get("stargazers_count", 0),
            "forks": meta_data.get("forks_count", 0),
            "open_issues": meta_data.get("open_issues_count", 0),
            "default_branch": meta_data.get("default_branch", "master"),
            "pushed_at": meta_data.get("pushed_at", ""),
            "language": meta_data.get("language") or "",
            "license": meta_data.get("license") or "",
        }

    # 2. Commits since cursor
    commits_data, err = _http_get_json(
        gitee_url(f"/repos/{repo}/commits", {"since": since_ts, "per_page": max_commits})
    )
    if err:
        warnings.append(f"gitee commits: {err}")
    elif isinstance(commits_data, list):
        for c in commits_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").splitlines()[0].strip()
            sha = c.get("sha", "")
            if is_noise_commit(msg):
                result["noise_commits_filtered"] += 1
                continue
            result["commits"].append({
                "sha": sha[:7],
                "message": msg,
                "author": (commit_obj.get("author") or {}).get("name", ""),
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://gitee.com/{repo}/commit/{sha}",
            })

    # 3. Dependency manifest shifts on Gitee
    for manifest in DEPENDENCY_MANIFESTS:
        m_data, m_err = _http_get_json(
            gitee_url(f"/repos/{repo}/commits", {"path": manifest, "since": since_ts, "per_page": 3})
        )
        if m_err or not isinstance(m_data, list) or not m_data:
            continue
        for c in m_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").splitlines()[0].strip()
            sha = c.get("sha", "")
            result["dependency_changes"].append({
                "manifest": manifest,
                "sha": sha[:7],
                "message": msg,
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://gitee.com/{repo}/commit/{sha}",
            })

    # 4. Open Issues on Gitee
    issues_data, err = _http_get_json(
        gitee_url(
            f"/repos/{repo}/issues",
            {"state": "open", "sort": "updated", "direction": "desc", "per_page": 10},
        )
    )
    if err:
        warnings.append(f"gitee issues: {err}")
    elif isinstance(issues_data, list):
        for it in issues_data:
            result["issues"].append({
                "number": it.get("number"),
                "title": it.get("title", ""),
                "comments": it.get("comments", 0),
                "upvotes": 0,
                "labels": [lb.get("name", "") for lb in (it.get("labels") or []) if isinstance(lb, dict)],
                "created_at": (it.get("created_at") or "")[:10],
                "updated_at": (it.get("updated_at") or "")[:10],
                "url": it.get("html_url", ""),
            })
        result["issues"].sort(key=lambda x: x["comments"], reverse=True)

    # 5. Open Pull Requests on Gitee
    pulls_data, err = _http_get_json(
        gitee_url(
            f"/repos/{repo}/pulls",
            {"state": "open", "sort": "updated", "direction": "desc", "per_page": 8},
        )
    )
    if err:
        warnings.append(f"gitee pulls: {err}")
    elif isinstance(pulls_data, list):
        for pr in pulls_data:
            result["pulls"].append({
                "number": pr.get("number"),
                "title": pr.get("title", ""),
                "comments": pr.get("comments", 0),
                "upvotes": 0,
                "labels": [lb.get("name", "") for lb in (pr.get("labels") or []) if isinstance(lb, dict)],
                "created_at": (pr.get("created_at") or "")[:10],
                "updated_at": (pr.get("updated_at") or "")[:10],
                "url": pr.get("html_url", ""),
            })

    # 6. Releases on Gitee
    rel_data, err = _http_get_json(gitee_url(f"/repos/{repo}/releases", {"per_page": 8, "direction": "desc"}))
    if err:
        warnings.append(f"gitee releases: {err}")
    elif isinstance(rel_data, list):
        for r in rel_data:
            pub = (r.get("created_at") or "")[:10]
            if since_date and pub and pub < since_date[:10]:
                continue
            body = (r.get("body") or "").strip()
            tag = r.get("tag_name", "")
            result["releases"].append({
                "tag": tag,
                "name": r.get("name") or tag,
                "published_at": pub,
                "url": f"https://gitee.com/{repo}/releases/tag/{tag}" if tag else result["url"],
                "excerpt": body[:280].replace("\r\n", "\n"),
            })

    return result


# ---------------------------------------------------------------------------
# Hacker News (Algolia) Signal Collector
# ---------------------------------------------------------------------------

def fetch_hn_threads(query_term: str, since_date: str, limit: int = 4) -> list[dict[str, Any]]:
    if not query_term:
        return []
    unix_since = _since_unix(since_date)
    q = urllib.parse.urlencode({
        "query": query_term,
        "tags": "story",
        "numericFilters": f"created_at_i>{unix_since},points>15",
        "hitsPerPage": limit,
    })
    data, err = _http_get_json(f"https://hn.algolia.com/api/v1/search?{q}", timeout=10)
    if err or not isinstance(data, dict):
        return []
    out: list[dict[str, Any]] = []
    for h in data.get("hits") or []:
        oid = h.get("objectID", "")
        out.append({
            "title": h.get("title", ""),
            "points": h.get("points", 0),
            "comments": h.get("num_comments", 0),
            "date": (h.get("created_at") or "")[:10],
            "url": f"https://news.ycombinator.com/item?id={oid}" if oid else (h.get("url") or ""),
        })
    return out


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------

def collect_project_signals(
    project_root: Path,
    since_override: str = "",
    include_hn: bool = True,
    update_cursor: bool = False,
) -> dict[str, Any]:
    wl = load_watchlist(project_root)
    github_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or _try_gh_cli_token()
    gitee_token = os.environ.get("GITEE_TOKEN") or ""
    default_since = since_override or wl.get("last_checked") or (dt.date.today() - dt.timedelta(days=90)).isoformat()

    target_results: list[dict[str, Any]] = []
    for target in wl.get("targets") or []:
        platform = detect_platform(target.get("url", ""), target.get("platform", ""))
        since_date = since_override or target.get("last_checked") or default_since
        if platform == "gitee":
            res = fetch_gitee_target(target, since_date=since_date, gitee_token=gitee_token)
        else:
            res = fetch_github_target(target, since_date=since_date, github_token=github_token)

        if include_hn:
            res["hn_threads"] = fetch_hn_threads(res["name"], since_date=since_date)
        target_results.append(res)

    payload = {
        "project": (wl.get("project") or {}).get("name") or project_root.name,
        "fetched_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "date": today_iso(),
        "default_since": default_since,
        "auth_status": {
            "github_authenticated": bool(github_token),
            "gitee_authenticated": bool(gitee_token),
        },
        "targets": target_results,
    }

    state_dir = project_root / ".alphadiff"
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / f"signals_{today_compact()}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (state_dir / "latest_signals.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if update_cursor and wl.get("exists"):
        wl["last_checked"] = today_iso()
        for t in wl.get("targets") or []:
            t["last_checked"] = today_iso()
        save_watchlist(project_root, wl)

    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch GitHub & Gitee OSS signals for alphadiff.")
    parser.add_argument("--project", default=".", help="Path to target project directory containing watchlist.yaml")
    parser.add_argument("--since", default="", help="Override start date (YYYY-MM-DD)")
    parser.add_argument("--no-hn", action="store_true", help="Skip Hacker News Algolia lookup")
    parser.add_argument("--update-cursor", action="store_true", help="Advance last_checked in watchlist.yaml to today")
    parser.add_argument("--json", action="store_true", help="Print full JSON result to stdout")
    args = parser.parse_args()

    project_root = Path(args.project).resolve()
    payload = collect_project_signals(
        project_root=project_root,
        since_override=args.since,
        include_hn=not args.no_hn,
        update_cursor=args.update_cursor,
    )

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"[alphadiff] Fetched signals for {payload['project']} ({len(payload['targets'])} targets)")
    for t in payload["targets"]:
        badge = "Gitee" if t["platform"] == "gitee" else "GitHub"
        print(
            f"  - [{badge}] {t['repo']} (since {t['since']}): "
            f"{len(t['commits'])} signal commits ({t['noise_commits_filtered']} noise filtered), "
            f"{len(t['dependency_changes'])} dep shifts, "
            f"{len(t['issues'])} issues, {len(t['releases'])} releases, {len(t['hn_threads'])} HN"
        )
        for w in t.get("warnings") or []:
            print(f"      ! warning: {w}")
    print(f"[alphadiff] Saved to {project_root / '.alphadiff' / 'latest_signals.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
