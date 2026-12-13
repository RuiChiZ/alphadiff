#!/usr/bin/env python3
"""Collect local context, GitHub and Gitee snapshots, and optional HN story links."""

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
    detect_platform,
    infer_repo_from_url,
    load_watchlist,
    save_watchlist,
    load_signals,
    today_compact,
    today_iso,
)

USER_AGENT = "alphadiff-xray/0.3 (+https://github.com/RuiChiZ/alphadiff)"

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


def valid_repo(repo: str) -> bool:
    return bool(re.fullmatch(r"[\w.-]+/[\w.-]+", repo or "")) and not {"..", "."}.intersection(repo.split("/"))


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


class _SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    """Keep authenticated requests on the original API host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(req.full_url)[:2] != urllib.parse.urlsplit(newurl)[:2]:
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _SameOriginRedirect())
_SYSTEM_OPENER = urllib.request.build_opener(_SameOriginRedirect())


def _http_get_json(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int = 10,
    prefer_direct: bool = False,
) -> tuple[Any, str | None]:
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)

    def _attempt(use_direct: bool) -> tuple[Any, str | None]:
        req = urllib.request.Request(url, headers=req_headers, method="GET")
        try:
            opener = _DIRECT_OPENER if use_direct else _SYSTEM_OPENER
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw), None
        except urllib.error.HTTPError as e:
            # Never store server error bodies or request URLs containing credentials.
            return None, f"HTTP {e.code}: {e.reason}"
        except Exception as e:
            return None, type(e).__name__

    data, err = _attempt(prefer_direct)
    # Auto-fallback between direct and system proxy on network/SSL timeout (crucial for Gitee + VPN users)
    if err and not err.startswith("HTTP "):
        data2, err2 = _attempt(not prefer_direct)
        if not err2:
            return data2, None
    return data, err


def _decode_b64_content(content: str, max_chars: int = 4000) -> str:
    if not content:
        return ""
    try:
        raw = base64.b64decode(content).decode("utf-8", errors="replace")
        return raw[:max_chars]
    except Exception:
        return ""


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
        try:
            import tomllib
        except ImportError:
            # Python < 3.11: limit the fallback to the project's dependencies list.
            block = re.search(r"(?ms)^\[project\]\s*(.*?)(?=^\[|\Z)", content)
            if block:
                match = re.search(r"""(?ms)^dependencies\s*=\s*\[(.*?)(?<=['"\s,])\]""", block[1])
                if match:
                    deps.extend(re.findall(r"""["']([^"']+)["']""", match[1]))
        else:
            try:
                config = tomllib.loads(content)
            except tomllib.TOMLDecodeError:
                return []
            project = config.get("project", {})
            if isinstance(project, dict) and isinstance(project.get("dependencies"), list):
                deps.extend(item for item in project["dependencies"] if isinstance(item, str))
            poetry = config.get("tool", {})
            for key in ("poetry", "dependencies"):
                poetry = poetry.get(key, {}) if isinstance(poetry, dict) else {}
            if isinstance(poetry, dict):
                deps.extend(name for name in poetry if name != "python")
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
            if entry.name in ignore_dirs:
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

    # Detect git remotes (GitHub / Gitee)
    remotes: list[str] = []
    try:
        res = subprocess.run(
            ["git", "-C", str(project_root), "remote", "-v"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if res.returncode == 0:
            for ln in res.stdout.splitlines():
                if "(push)" in ln:
                    remote = re.sub(r"(https?://)[^/\s]+@", r"\1", ln.strip())
                    remotes.append(re.sub(r"[?#][^\s]+", "", remote))
    except Exception:
        pass

    return {
        "name": project_root.name,
        "path": str(project_root),
        "top_level_tree": top_entries[:40],
        "readme_excerpt": readme_excerpt,
        "manifests": manifests,
        "remotes": remotes,
    }


# ---------------------------------------------------------------------------
# GitHub Deep X-Ray Collector
# ---------------------------------------------------------------------------

def fetch_github_target(
    target: dict[str, Any],
    since_date: str,
    github_token: str = "",
    max_commits: int = 25,
    deep: bool = True,
) -> dict[str, Any]:
    repo = target.get("repo") or infer_repo_from_url(target.get("url", ""))
    api_base = (target.get("api_base") or "https://api.github.com").rstrip("/")
    since_ts = _since_iso_timestamp(since_date)
    headers = {"Accept": "application/vnd.github+json"}
    if github_token and api_base == "https://api.github.com":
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
        "readme_excerpt": "",
        "top_level_tree": [],
        "tech_stack": {},
        "documents": [],
        "commits": [],
        "noise_commits_filtered": 0,
        "dependency_changes": [],
        "issues": [],
        "pulls": [],
        "releases": [],
        "hn_threads": [],
        "warnings": warnings,
    }
    if not valid_repo(repo):
        warnings.append("Invalid GitHub repo slug (expected owner/repo).")
        return result

    # 1. Repo metadata
    meta_data, err = _http_get_json(f"{api_base}/repos/{repo}", headers)
    if err:
        warnings.append(f"repo meta: {err}")
        return result
    elif isinstance(meta_data, dict):
        result["meta"] = {
            "description": meta_data.get("description") or "",
            "homepage": meta_data.get("homepage") or "",
            "stars": meta_data.get("stargazers_count", 0),
            "forks": meta_data.get("forks_count", 0),
            "open_issues": meta_data.get("open_issues_count", 0),
            "default_branch": meta_data.get("default_branch", "main"),
            "pushed_at": (meta_data.get("pushed_at") or "")[:10],
            "language": meta_data.get("language") or "",
            "topics": meta_data.get("topics") or [],
            "license": (meta_data.get("license") or {}).get("spdx_id", ""),
        }

    # 2. Deep X-Ray: README + top-level tree + actual dependency manifests
    found_manifests: list[str] = []
    if deep:
        rd, r_err = _http_get_json(f"{api_base}/repos/{repo}/readme", headers)
        if r_err and not r_err.startswith("HTTP 404"):
            warnings.append(f"README: {r_err}")
        if not r_err and isinstance(rd, dict) and rd.get("content"):
            if rd.get("html_url"):
                result["documents"].append({"name": "README", "url": rd["html_url"]})
            result["readme_excerpt"] = _clean_excerpt(_decode_b64_content(rd["content"], 6000), 3200)

        tree_data, t_err = _http_get_json(f"{api_base}/repos/{repo}/contents", headers)
        if t_err:
            warnings.append(f"tree: {t_err}")
        if not t_err and isinstance(tree_data, list):
            for entry in tree_data:
                ename = entry.get("name", "")
                etype = entry.get("type", "file")
                if len(result["top_level_tree"]) < 45:
                    result["top_level_tree"].append({"name": ename, "type": etype})
                if ename in DEPENDENCY_MANIFESTS:
                    found_manifests.append(ename)

        for mf in found_manifests[:4]:
            mf_data, mf_err = _http_get_json(f"{api_base}/repos/{repo}/contents/{urllib.parse.quote(mf)}", headers)
            if mf_err:
                warnings.append(f"{mf}: {mf_err}")
            if not mf_err and isinstance(mf_data, dict) and mf_data.get("content"):
                if mf_data.get("html_url"):
                    result["documents"].append({"name": mf, "url": mf_data["html_url"]})
                raw_mf = _decode_b64_content(mf_data["content"], 16000)
                deps = _extract_dependencies_from_manifest(mf, raw_mf)
                if deps:
                    result["tech_stack"][mf] = deps

    # 3. Commits since cursor
    q = urllib.parse.urlencode({"since": since_ts, "per_page": max_commits})
    commits_data, err = _http_get_json(f"{api_base}/repos/{repo}/commits?{q}", headers)
    if err:
        warnings.append(f"commits: {err}")
    elif isinstance(commits_data, list):
        for c in commits_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").partition("\n")[0].strip()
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

    # 4. Dependency manifest shift history (only for manifests that exist in the repo)
    for manifest in found_manifests:
        mq = urllib.parse.urlencode({"path": manifest, "since": since_ts, "per_page": 3})
        m_data, m_err = _http_get_json(f"{api_base}/repos/{repo}/commits?{mq}", headers)
        if m_err:
            warnings.append(f"{manifest} history: {m_err}")
        if m_err or not isinstance(m_data, list) or not m_data:
            continue
        for c in m_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").partition("\n")[0].strip()
            sha = c.get("sha", "")
            result["dependency_changes"].append({
                "manifest": manifest,
                "sha": sha[:7],
                "message": msg,
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://github.com/{repo}/commit/{sha}",
            })

    # 5. Top Upvoted Open Issues WITH body excerpts & top comments (Voice of Customer)
    sq = urllib.parse.urlencode({
        "q": f"repo:{repo} is:issue is:open",
        "sort": "reactions-+1",
        "order": "desc",
        "per_page": 8,
    })
    search_data, s_err = _http_get_json(f"{api_base}/search/issues?{sq}", headers)
    issues_list: list[dict[str, Any]] = []
    if not s_err and isinstance(search_data, dict) and isinstance(search_data.get("items"), list):
        issues_list = search_data["items"]
    else:
        # Fallback to repo issues endpoint
        iq = urllib.parse.urlencode({"state": "open", "sort": "comments", "direction": "desc", "per_page": 12})
        fallback_data, fb_err = _http_get_json(f"{api_base}/repos/{repo}/issues?{iq}", headers)
        if fb_err:
            warnings.append(f"issues: {fb_err}")
        elif isinstance(fallback_data, list):
            issues_list = [x for x in fallback_data if "pull_request" not in x]

    for it in issues_list[:8]:
        reactions = it.get("reactions") or {}
        result["issues"].append({
            "number": it.get("number"),
            "title": it.get("title", ""),
            "body_excerpt": _clean_excerpt(it.get("body") or "", 700),
            "top_comments": [],
            "comments": it.get("comments", 0),
            "upvotes": reactions.get("+1", 0),
            "labels": [lb.get("name", "") for lb in (it.get("labels") or []) if isinstance(lb, dict)],
            "created_at": (it.get("created_at") or "")[:10],
            "updated_at": (it.get("updated_at") or "")[:10],
            "url": it.get("html_url", ""),
        })
    result["issues"].sort(key=lambda x: (x["upvotes"], x["comments"]), reverse=True)

    # Fetch top 2 comments for the top 4 pain-point issues
    if deep:
        for top_issue in result["issues"][:4]:
            if top_issue["comments"] <= 0:
                continue
            c_data, c_err = _http_get_json(
                f"{api_base}/repos/{repo}/issues/{top_issue['number']}/comments?per_page=4",
                headers,
            )
            if c_err:
                warnings.append(f"comments: {c_err}")
            if not c_err and isinstance(c_data, list):
                for cm in c_data[:3]:
                    user = (cm.get("user") or {}).get("login", "")
                    if user.endswith("[bot]"):
                        continue
                    top_issue["top_comments"].append({
                        "url": cm.get("html_url") or top_issue["url"],
                        "author": user,
                        "upvotes": (cm.get("reactions") or {}).get("+1", 0),
                        "excerpt": _clean_excerpt(cm.get("body") or "", 420),
                    })

    # 6. Releases with rich changelog notes
    rel_data, err = _http_get_json(f"{api_base}/repos/{repo}/releases?per_page=6", headers)
    if err:
        warnings.append(f"releases: {err}")
    elif isinstance(rel_data, list):
        for r in rel_data:
            pub = (r.get("published_at") or r.get("created_at") or "")[:10]
            if since_date and pub and pub < since_date[:10]:
                continue
            result["releases"].append({
                "tag": r.get("tag_name", ""),
                "name": r.get("name") or r.get("tag_name", ""),
                "published_at": pub,
                "url": r.get("html_url", ""),
                "excerpt": _clean_excerpt(r.get("body") or "", 1200),
            })

    return result


# ---------------------------------------------------------------------------
# Gitee Deep X-Ray Collector (OpenAPI v5)
# ---------------------------------------------------------------------------

def fetch_gitee_target(
    target: dict[str, Any],
    since_date: str,
    gitee_token: str = "",
    max_commits: int = 25,
    deep: bool = True,
) -> dict[str, Any]:
    repo = target.get("repo") or infer_repo_from_url(target.get("url", ""))
    api_base = (target.get("api_base") or "https://gitee.com/api/v5").rstrip("/")
    since_ts = _since_iso_timestamp(since_date)

    def gitee_url(path: str, params: dict[str, Any] | None = None) -> str:
        p = dict(params or {})
        if gitee_token and api_base == "https://gitee.com/api/v5":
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
        "readme_excerpt": "",
        "top_level_tree": [],
        "tech_stack": {},
        "documents": [],
        "commits": [],
        "noise_commits_filtered": 0,
        "dependency_changes": [],
        "issues": [],
        "pulls": [],
        "releases": [],
        "hn_threads": [],
        "warnings": warnings,
    }
    if not valid_repo(repo):
        warnings.append("Invalid Gitee repo slug (expected owner/repo).")
        return result

    def gitee_get(path: str, params: dict[str, Any] | None = None) -> tuple[Any, str | None]:
        return _http_get_json(gitee_url(path, params), prefer_direct=True)

    # 1. Repo metadata
    meta_data, err = gitee_get(f"/repos/{repo}")
    if err:
        warnings.append(f"gitee repo meta: {err}")
        return result
    elif isinstance(meta_data, dict):
        result["meta"] = {
            "description": meta_data.get("description") or "",
            "homepage": meta_data.get("homepage") or "",
            "stars": meta_data.get("stargazers_count", 0),
            "forks": meta_data.get("forks_count", 0),
            "open_issues": meta_data.get("open_issues_count", 0),
            "default_branch": meta_data.get("default_branch", "master"),
            "pushed_at": (meta_data.get("pushed_at") or "")[:10],
            "language": meta_data.get("language") or "",
            "topics": [],
            "license": meta_data.get("license") or "",
        }

    # 2. Deep X-Ray on Gitee: README + root directory + real dependency manifests
    found_manifests: list[str] = []
    if deep:
        rd, r_err = gitee_get(f"/repos/{repo}/readme")
        if r_err and not r_err.startswith("HTTP 404"):
            warnings.append(f"README: {r_err}")
        if not r_err and isinstance(rd, dict) and rd.get("content"):
            if rd.get("html_url"):
                result["documents"].append({"name": "README", "url": rd["html_url"]})
            result["readme_excerpt"] = _clean_excerpt(_decode_b64_content(rd["content"], 6000), 3200)

        tree_data, t_err = gitee_get(f"/repos/{repo}/contents/")
        if t_err:
            warnings.append(f"tree: {t_err}")
        if not t_err and isinstance(tree_data, list):
            for entry in tree_data:
                ename = entry.get("name", "")
                etype = entry.get("type", "file")
                if len(result["top_level_tree"]) < 45:
                    result["top_level_tree"].append({"name": ename, "type": etype})
                if ename in DEPENDENCY_MANIFESTS:
                    found_manifests.append(ename)

        for mf in found_manifests[:4]:
            mf_data, mf_err = gitee_get(f"/repos/{repo}/contents/{urllib.parse.quote(mf)}")
            if mf_err:
                warnings.append(f"{mf}: {mf_err}")
            if not mf_err and isinstance(mf_data, dict) and mf_data.get("content"):
                if mf_data.get("html_url"):
                    result["documents"].append({"name": mf, "url": mf_data["html_url"]})
                raw_mf = _decode_b64_content(mf_data["content"], 16000)
                deps = _extract_dependencies_from_manifest(mf, raw_mf)
                if deps:
                    result["tech_stack"][mf] = deps

    # 3. Commits since cursor
    commits_data, err = gitee_get(f"/repos/{repo}/commits", {"since": since_ts, "per_page": max_commits})
    if err:
        warnings.append(f"gitee commits: {err}")
    elif isinstance(commits_data, list):
        for c in commits_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").partition("\n")[0].strip()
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

    # 4. Dependency manifest shifts on Gitee
    for manifest in found_manifests:
        m_data, m_err = gitee_get(f"/repos/{repo}/commits", {"path": manifest, "since": since_ts, "per_page": 3})
        if m_err:
            warnings.append(f"{manifest} history: {m_err}")
        if m_err or not isinstance(m_data, list) or not m_data:
            continue
        for c in m_data:
            commit_obj = c.get("commit") or {}
            msg = (commit_obj.get("message") or "").partition("\n")[0].strip()
            sha = c.get("sha", "")
            result["dependency_changes"].append({
                "manifest": manifest,
                "sha": sha[:7],
                "message": msg,
                "date": ((commit_obj.get("author") or {}).get("date") or "")[:10],
                "url": c.get("html_url") or f"https://gitee.com/{repo}/commit/{sha}",
            })

    # 5. Open Issues WITH body excerpts + top comments on Gitee
    issues_data, err = gitee_get(
        f"/repos/{repo}/issues",
        {"state": "open", "sort": "updated", "direction": "desc", "per_page": 10},
    )
    if err:
        warnings.append(f"gitee issues: {err}")
    elif isinstance(issues_data, list):
        for it in issues_data:
            result["issues"].append({
                "number": it.get("number"),
                "title": it.get("title", ""),
                "body_excerpt": _clean_excerpt(it.get("body") or "", 700),
                "top_comments": [],
                "comments": it.get("comments", 0),
                "upvotes": 0,
                "labels": [lb.get("name", "") for lb in (it.get("labels") or []) if isinstance(lb, dict)],
                "created_at": (it.get("created_at") or "")[:10],
                "updated_at": (it.get("updated_at") or "")[:10],
                "url": it.get("html_url", ""),
            })
        result["issues"].sort(key=lambda x: x["comments"], reverse=True)

        if deep:
            for top_issue in result["issues"][:4]:
                if top_issue["comments"] <= 0:
                    continue
                c_data, c_err = gitee_get(f"/repos/{repo}/issues/{top_issue['number']}/comments", {"per_page": 4})
                if c_err:
                    warnings.append(f"comments: {c_err}")
                if not c_err and isinstance(c_data, list):
                    for cm in c_data[:3]:
                        top_issue["top_comments"].append({
                            "url": cm.get("html_url") or top_issue["url"],
                            "author": (cm.get("user") or {}).get("login", ""),
                            "upvotes": 0,
                            "excerpt": _clean_excerpt(cm.get("body") or "", 420),
                        })

    # 6. Open Pull Requests on Gitee
    pulls_data, err = gitee_get(
        f"/repos/{repo}/pulls",
        {"state": "open", "sort": "updated", "direction": "desc", "per_page": 8},
    )
    if err:
        warnings.append(f"gitee pulls: {err}")
    elif isinstance(pulls_data, list):
        for pr in pulls_data:
            result["pulls"].append({
                "number": pr.get("number"),
                "title": pr.get("title", ""),
                "body_excerpt": _clean_excerpt(pr.get("body") or "", 500),
                "comments": pr.get("comments", 0),
                "upvotes": 0,
                "labels": [lb.get("name", "") for lb in (pr.get("labels") or []) if isinstance(lb, dict)],
                "created_at": (pr.get("created_at") or "")[:10],
                "updated_at": (pr.get("updated_at") or "")[:10],
                "url": pr.get("html_url", ""),
            })

    # 7. Releases on Gitee with full body excerpts
    rel_data, err = gitee_get(f"/repos/{repo}/releases", {"per_page": 6, "direction": "desc"})
    if err:
        warnings.append(f"gitee releases: {err}")
    elif isinstance(rel_data, list):
        for r in rel_data:
            pub = (r.get("created_at") or "")[:10]
            if since_date and pub and pub < since_date[:10]:
                continue
            tag = r.get("tag_name", "")
            result["releases"].append({
                "tag": tag,
                "name": r.get("name") or tag,
                "published_at": pub,
                "url": f"https://gitee.com/{repo}/releases/tag/{tag}" if tag else result["url"],
                "excerpt": _clean_excerpt(r.get("body") or "", 1200),
            })

    return result


# ---------------------------------------------------------------------------
# Hacker News (Algolia) Collector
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

def compare_snapshots(current: dict, previous: dict | None) -> dict:
    """Return observed changes. A missing item may simply have fallen off a page."""
    if current.get("warnings") or (previous and previous.get("warnings")):
        return {"status": "incomplete"}
    if previous is None:
        return {"status": "baseline"}
    changes = {"status": "compared", "first_seen": [], "updated_issues": []}
    for group in ("releases", "commits", "issues", "pulls", "hn_threads"):
        old = {item["url"]: item for item in previous.get(group, []) if item.get("url")}
        for item in current.get(group, []):
            url = item.get("url")
            if not url:
                continue
            if url not in old:
                changes["first_seen"].append({"kind": group, "url": url})
            elif group == "issues" and any(
                item.get(k) != old[url].get(k)
                for k in ("title", "body_excerpt", "comments", "updated_at")
            ):
                changes["updated_issues"].append(url)
    return changes


def collect_project_signals(
    project_root: Path,
    since_override: str = "",
    include_hn: bool = False,
    update_cursor: bool = False,
    deep: bool = True,
    scan_local_only: bool = False,
) -> dict[str, Any]:
    if not project_root.is_dir():
        raise ValueError(f"Project directory does not exist: {project_root}")
    local_profile = scan_local_project(project_root)
    if scan_local_only:
        state_dir = project_root / ".alphadiff"
        state_dir.mkdir(parents=True, exist_ok=True)
        (state_dir / "local_profile.json").write_text(
            json.dumps(local_profile, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return {"local_project": local_profile, "targets": []}

    wl = load_watchlist(project_root)
    if not wl.get("targets"):
        raise ValueError("Add at least one GitHub or Gitee target to watchlist.yaml, or use --scan-local-only.")
    previous = load_signals(project_root)
    prior = {(t["platform"], t["repo"]): t for t in previous["targets"]}
    github_token = ""
    if any(t["platform"] == "github" and not t.get("api_base") for t in wl["targets"]):
        github_token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or _try_gh_cli_token()
    gitee_token = os.environ.get("GITEE_TOKEN") or ""
    default_since = since_override or wl.get("last_checked") or (dt.date.today() - dt.timedelta(days=90)).isoformat()

    target_results: list[dict[str, Any]] = []
    for target in wl.get("targets") or []:
        platform = detect_platform(target.get("url", ""), target.get("platform", ""))
        since_date = since_override or target.get("last_checked") or default_since
        try:
            dt.date.fromisoformat(since_date)
        except ValueError:
            raise ValueError(f"Invalid start date {since_date!r}, expected YYYY-MM-DD") from None
        if platform == "gitee":
            res = fetch_gitee_target(target, since_date=since_date, gitee_token=gitee_token, deep=deep)
        else:
            res = fetch_github_target(target, since_date=since_date, github_token=github_token, deep=deep)

        if include_hn:
            res["hn_threads"] = fetch_hn_threads(res["name"], since_date=since_date)
        res["changes"] = compare_snapshots(res, prior.get((platform, res["repo"])))
        target_results.append(res)

    payload = {
        "schema_version": "0.3",
        "project": (wl.get("project") or {}).get("name") or project_root.name,
        "fetched_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "date": today_iso(),
        "default_since": default_since,
        "auth_status": {
            "github_authenticated": bool(github_token),
            "gitee_authenticated": bool(gitee_token),
        },
        "local_project": local_profile,
        "targets": target_results,
    }

    state_dir = project_root / ".alphadiff"
    state_dir.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(payload, indent=2, ensure_ascii=False)
    if any(t["warnings"] for t in target_results):
        # Preserve the successful baseline for retries, including same-day retries.
        (state_dir / "partial_signals.json").write_text(encoded, encoding="utf-8")
        return payload
    (state_dir / f"signals_{today_compact()}.json").write_text(encoded, encoding="utf-8")
    (state_dir / "latest_signals.json").write_text(encoded, encoding="utf-8")

    if update_cursor and wl.get("exists"):
        wl["last_checked"] = today_iso()
        for t in wl.get("targets") or []:
            t["last_checked"] = today_iso()
        save_watchlist(project_root, wl)

    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Deep X-Ray signal collector for alphadiff (GitHub + Gitee + Local).")
    parser.add_argument("--project", default=".", help="Path to target project directory (e.g., flagship/)")
    parser.add_argument("--since", default="", help="Override start date (YYYY-MM-DD)")
    hn = parser.add_mutually_exclusive_group()
    hn.add_argument("--hn", action="store_true", help="Send target names to Algolia for Hacker News stories")
    hn.add_argument("--no-hn", dest="hn", action="store_false", help=argparse.SUPPRESS)
    parser.set_defaults(hn=False)
    parser.add_argument("--shallow", action="store_true", help="Skip deep README/tree/manifest/comment extraction")
    parser.add_argument("--scan-local-only", action="store_true", help="Only scan local project context (Phase 1 safe)")
    parser.add_argument("--update-cursor", action="store_true", help="Advance last_checked in watchlist.yaml to today")
    parser.add_argument("--json", action="store_true", help="Print full JSON result to stdout")
    args = parser.parse_args()

    project_root = Path(args.project).resolve()
    try:
        payload = collect_project_signals(
            project_root=project_root,
            since_override=args.since,
            include_hn=args.hn,
            update_cursor=args.update_cursor,
            deep=not args.shallow,
            scan_local_only=args.scan_local_only,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    incomplete = any(t["warnings"] for t in payload["targets"])
    if incomplete:
        print("[alphadiff] Partial snapshot. Check warnings before retrying. Cursor unchanged.", file=sys.stderr)

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return int(incomplete)

    if args.scan_local_only:
        lp = payload["local_project"]
        print(f"[alphadiff] Local scan of {lp['name']}: {len(lp['top_level_tree'])} entries, manifests={list(lp['manifests'].keys())}")
        return 0

    print(f"[alphadiff] Deep X-Ray complete for {payload['project']} ({len(payload['targets'])} targets)")
    for t in payload["targets"]:
        badge = "Gitee" if t["platform"] == "gitee" else "GitHub"
        print(
            f"  - [{badge}] {t['repo']} (★{t['meta'].get('stars', '-')}, since {t['since']}): "
            f"README={len(t['readme_excerpt'])}ch, stack={list(t['tech_stack'].keys())}, "
            f"{len(t['commits'])} signal commits ({t['noise_commits_filtered']} filtered), "
            f"{len(t['issues'])} issues (with bodies/comments), {len(t['releases'])} releases"
        )
        delta = t["changes"]
        if delta["status"] == "compared":
            print(f"      {len(delta['first_seen'])} first seen, {len(delta['updated_issues'])} updated issues")
        for w in t.get("warnings") or []:
            print(f"      ! warning: {w}")
    filename = "partial_signals.json" if incomplete else "latest_signals.json"
    print(f"[alphadiff] Saved {project_root / '.alphadiff' / filename}")
    return int(incomplete)


if __name__ == "__main__":
    raise SystemExit(main())
