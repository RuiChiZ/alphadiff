#!/usr/bin/env python3
"""Collect an agent's shortlist of public product documentation for an offline issue."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import ipaddress
import json
import re
import socket
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urldefrag
from urllib.request import HTTPRedirectHandler, Request, build_opener, getproxies, proxy_bypass

if __package__:
    from .history import atomic_write, digest, valid_run_id
    from .review import required
else:
    from history import atomic_write, digest, valid_run_id
    from review import required

KINDS = ("help", "product", "release", "reference", "example", "feedback", "readme", "screenshot")
MAX_BYTES = 3 * 1024 * 1024
MAX_TEXT = 160000


def public_url(url):
    """Keep public source links separate from local paths, credentials and signed URLs."""
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.username is not None or parsed.port not in (443, None)
            or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host)
            or host.endswith((".local", ".internal", ".localhost", ".lan", ".home"))
            or parsed.query or re.search(r"[\s\\\x00-\x1f]", url)):
        raise ValueError("Use a public HTTPS source without credentials, private hosts or query strings")
    return url


def check_host(url):
    host = urlsplit(public_url(url)).hostname
    # The configured HTTPS proxy resolves and filters destinations in managed environments.
    if getproxies().get("https") and not proxy_bypass(host):
        return
    for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(item[4][0]).is_global:
            raise ValueError("Non-public destination")


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(req.full_url).hostname != urlsplit(newurl).hostname:
            raise ValueError("Use the canonical URL for a cross-site redirect")
        check_host(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    """Anonymous reads only. Never reuse forge credentials or project headers."""
    check_host(url)
    req = Request(url, headers={"User-Agent": "AlphaDiff/0.7 (public product documentation)"})
    with build_opener(PublicRedirect()).open(req, timeout=15) as response:
        return response.read(MAX_BYTES + 1), response.headers.get_content_type()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.chunks = []
        self.links = []
        self.link = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "template", "noscript"):
            self.skip += 1
        if not self.skip and tag == "a":
            self.link = (dict(attrs).get("href"), len(self.chunks))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "template", "noscript"):
            self.skip = max(0, self.skip - 1)
        if tag == "a" and self.link:
            href, start = self.link
            if href:
                self.links.append((href, " ".join(self.chunks[start:])[:150]))
            self.link = None

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.chunks.append(data.strip())


def leads(links, base, terms):
    """Rank same-site documentation links locally. Never fetch a discovered URL implicitly."""
    found = {}
    for href, label in links:
        try:
            url = public_url(urldefrag(urljoin(base, href)).url)
        except ValueError:
            continue
        if url == urldefrag(base).url or urlsplit(url).hostname != urlsplit(base).hostname:
            continue
        text = (label + " " + urlsplit(url).path).casefold()
        score = sum(t.casefold() in text for t in terms)
        if score:
            found[url] = {"url": url, "title": label, "score": score}
    return sorted(found.values(), key=lambda x: -x["score"])[:8]


def png(data):
    if (len(data) < 33 or len(data) > MAX_BYTES or not data.startswith(b"\x89PNG\r\n\x1a\n")
            or data[12:16] != b"IHDR" or data[-8:-4] != b"IEND"):
        raise ValueError("Expected a bounded PNG screenshot")
    width, height = struct.unpack(">II", data[16:24])
    if not (0 < width * height <= 18000000):
        raise ValueError("Invalid screenshot dimensions")
    return base64.b64encode(data).decode("ascii")


def extract(url, kind, body, mime, terms):
    if len(body) > MAX_BYTES:
        raise ValueError("Source larger than 3 MiB")
    if kind == "screenshot":
        return {"png": png(body)}
    raw = body.decode("utf-8-sig", errors="replace")
    suggestions = []
    if mime == "text/html" or re.match(r"\s*<(?:!doctype html|html)", raw, re.I):
        page = Page()
        page.feed(raw)
        raw = " ".join(page.chunks)
        suggestions = leads(page.links, url, terms)
    elif urlsplit(url).hostname == "pypi.org" and urlsplit(url).path.endswith("/json"):
        # Publisher documentation only. Do not include package artifacts, release lists or wheels.
        raw = json.loads(raw)["info"]["description"]
    elif mime == "application/json" or urlsplit(url).path.endswith(".json"):
        raw = json.dumps(json.loads(raw), ensure_ascii=False, indent=2)
    if not isinstance(raw, str) or len(raw.strip()) < 30 or "\x00" in raw:
        raise ValueError("No usable page text")
    return {"text": raw[:MAX_TEXT], "truncated": len(raw) > MAX_TEXT, "leads": suggestions}


def slug(obj):
    key = required(obj, "id")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,60}", key):
        raise ValueError("Use short lowercase IDs")
    return key


def prepare(plan, *, external=False):
    if not isinstance(plan, dict):
        raise ValueError("Expected a research plan")
    if external:
        if set(plan) - {"terms", "products"}:
            raise ValueError("Public plans accept only terms and products")
    else:
        required(plan, "name")
    terms = plan.get("terms", [])
    if not isinstance(terms, list) or len(terms) > 20 or not all(isinstance(t, str) and t.strip() for t in terms):
        raise ValueError("Use up to 20 local search terms")
    items = plan.get("products")
    if not isinstance(items, list) or not 1 <= len(items) <= 16:
        raise ValueError("Shortlist 1–16 products")
    products, sources, urls = {}, {}, set()
    for p in items:
        key = slug(p)
        if key in products or not isinstance(p.get("commercial"), bool):
            raise ValueError("Specify unique product ID and commercial status")
        products[key] = {"name": required(p, "name"), "commercial": p["commercial"]}
        if external:
            if set(p) - {"id", "name", "field", "commercial", "website", "sources"}:
                raise ValueError("Describe external products without a target or competitor role")
            products[key]["field"] = required(p, "field")
        else:
            if p.get("role") not in ("peer", "cross"):
                raise ValueError("Specify peer/cross role")
            products[key]["role"] = p["role"]
        if "website" in p:
            products[key]["website"] = public_url(required(p, "website"))
        if not isinstance(p.get("sources"), list) or not p["sources"]:
            raise ValueError("Each product needs sources")
        for doc in p["sources"]:
            ident = key + "/" + slug(doc)
            if external and set(doc) - {"id", "url", "kind", "title", "excerpt"}:
                raise ValueError("Unexpected source field")
            url = public_url(required(doc, "url"))
            if ident in sources or url in urls or doc.get("kind") not in KINDS:
                raise ValueError(f"Duplicate or invalid source {ident}")
            urls.add(url)
            sources[ident] = {"product": key, "url": url, "kind": doc["kind"]}
            if "title" in doc:
                sources[ident]["title"] = required(doc, "title")[:100]
            if "excerpt" in doc:
                if doc["kind"] == "screenshot":
                    raise ValueError("A screenshot requires a PNG")
                sources[ident].update(supplied=True, text=required(doc, "excerpt")[:MAX_TEXT])
    if len(sources) > 36:
        raise ValueError("At most 36 sources per run")
    return products, sources


def folder(root):
    return root / ".alphadiff/research"


def latest_id(root):
    path = folder(root) / "latest"
    if not path.exists():
        return None
    ident = path.read_text(encoding="utf-8").strip()
    if not valid_run_id(ident):
        raise ValueError("Invalid research pointer")
    return ident


def load(root, run_id=None):
    ident = run_id or latest_id(root)
    if not valid_run_id(ident):
        raise ValueError("Run research.py before building an issue")
    data = json.loads((folder(root) / "runs" / (ident + ".json")).read_text(encoding="utf-8"))
    if (not isinstance(data, dict) or data.get("schema_version") != "0.6" or data.get("run_id") != ident
            or not all(isinstance(data.get(k), dict) for k in ("products", "sources", "catalog"))):
        raise ValueError("Invalid research archive")
    return data


def read_documents(sources, terms, catalog, get):
    for source in sources.values():
        url = source["url"]
        try:
            if not source.get("supplied"):
                source.update(extract(url, source["kind"], *get(url), terms))
            fingerprint = digest(source.get("text") or source["png"])
            source["state"] = ("new" if url not in catalog else
                               "unchanged" if catalog[url] == fingerprint else "updated")
            catalog[url] = fingerprint
        except (OSError, ValueError, KeyError, TypeError, URLError) as error:
            source["error"] = ("HTTP " + str(error.code) if isinstance(error, HTTPError)
                               else type(error).__name__)


def collect(root, plan, get=fetch):
    products, sources = prepare(plan)
    previous = latest_id(root)
    catalog = load(root, previous)["catalog"].copy() if previous else {}
    read_documents(sources, plan.get("terms", []), catalog, get)
    now = dt.datetime.now(dt.timezone.utc)
    ident = now.strftime("%Y%m%dT%H%M%S%fZ")
    snapshot = {"project": plan["name"], "schema_version": "0.6", "date": now.date().isoformat(),
                "run_id": ident, "previous": previous, "catalog": catalog,
                "products": products, "sources": sources}
    base = folder(root)
    base.mkdir(parents=True, exist_ok=True)
    lock = base / "publishing.lock"
    lock.touch(exist_ok=False)
    try:
        if latest_id(root) != previous:
            raise ValueError("Another collection finished first. Retry with the new catalog.")
        atomic_write(base / "runs" / (ident + ".json"), json.dumps(snapshot, ensure_ascii=False, indent=2))
        atomic_write(base / "latest", ident)
    finally:
        lock.unlink()
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--plan", type=Path, help="Defaults to .alphadiff/research-plan.json")
    parser.add_argument("--read", help="Print one stored product/source without networking")
    parser.add_argument("--run", help="Snapshot for --read")
    args = parser.parse_args()
    root = args.project.resolve()
    try:
        if args.read:
            source = load(root, args.run)["sources"].get(args.read, {})
            if not source.get("text"):
                raise ValueError("No readable text for that source")
            print(source["text"])
            return 0
        if args.run or not root.is_dir():
            raise ValueError("Use a project directory and reserve --run for --read")
        plan = args.plan or root / ".alphadiff/research-plan.json"
        run = collect(root, json.loads(plan.read_text(encoding="utf-8")))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(folder(root) / "runs" / (run["run_id"] + ".json"))
    for key, doc in run["sources"].items():
        print(key, doc.get("error") or doc["state"], "excerpt" if doc.get("supplied") else doc["kind"],
              "truncated" if doc.get("truncated") else "")
        for lead in doc.get("leads", []):
            print("  ↳", lead["title"], lead["url"])
    return int(any("error" in doc for doc in run["sources"].values()))


if __name__ == "__main__":
    sys.exit(main())
