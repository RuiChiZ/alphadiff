"""One-way repeat checking. Historical prose never becomes input to the writer."""
from __future__ import annotations

import json
import re
import unicodedata
from html.parser import HTMLParser

if __package__:
    from .history import digest
else:
    from history import digest


def compact(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())


def empty():
    return {"topics": [], "titles": [], "quotes": []}


def add(index, kind, value):
    if not isinstance(value, str):
        return
    key = compact(value)
    if not key:
        return
    if kind == "titles":
        # Fingerprint character phrases rather than retaining the name of a local project.
        if 5 <= len(key) < 10:
            index[kind].append([digest(key)])
        elif len(key) >= 10:
            index[kind].append(sorted({digest(key[i:i+4]) for i in range(len(key)-3)}))
    else:
        index[kind].append(digest(key))


def index_issue(data):
    index = empty()
    add(index, "topics", data.get("topic"))
    add(index, "titles", data.get("headline"))
    add(index, "titles", data.get("application", {}).get("title"))
    sample = data.get("sample", {})
    add(index, "titles", sample.get("title"))
    for case in data.get("cases", []):
        add(index, "titles", case.get("title"))
        for fact in case.get("facts", []):
            for ref in fact.get("evidence", []):
                add(index, "quotes", ref.get("quote"))
    for idea in data.get("opportunities", []):
        add(index, "titles", idea.get("title"))
    for idea in data.get("ideas", []):
        add(index, "titles", idea.get("title"))
        for ref in idea.get("origins", []):
            add(index, "quotes", ref.get("quote"))
    return index


class OldReport(HTMLParser):
    """Reduce legacy exported HTML to heading and passage hashes. Never execute or follow links."""
    def __init__(self):
        super().__init__()
        self.index = empty()
        self.tag = None
        self.chunks = []

    def handle_starttag(self, tag, attrs):
        if tag in ("h1", "h2", "blockquote") or (tag == "h3" and "data-title" in dict(attrs)):
            self.tag = tag
            self.chunks = []
        elif tag == "br" and self.tag == "blockquote":
            self.handle_endtag("blockquote")

    def handle_data(self, text):
        if self.tag:
            self.chunks.append(text)

    def handle_endtag(self, tag):
        if tag == self.tag:
            add(self.index, "quotes" if tag == "blockquote" else "titles", "".join(self.chunks))
            self.tag, self.chunks = None, []


def fingerprints(root, priors=()):
    base = root / ".alphadiff"
    if any(not path.is_file() or path.is_symlink() or path.suffix.lower() not in (".html", ".htm", ".json")
           for path in priors):
        raise ValueError("Use existing HTML or JSON files as historical reports")
    paths = [root / "alphadiff-report.html", *priors]
    for directory in ("hitl/index", "strategy/index", "fieldwork/index", "research/issues", "discovery/stories"):
        folder = base / directory
        if folder.resolve().is_relative_to(root.resolve()):
            paths.extend(folder.glob("*.json"))
    for path in dict.fromkeys(paths):
        if (not path.is_file() or path.is_symlink()
                or (path not in priors and not path.resolve().is_relative_to(root.resolve()))):
            continue
        if path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Historical report exceeds the 64 MiB comparison limit")
        try:
            if path.suffix.lower() in (".html", ".htm"):
                report = OldReport()
                report.feed(path.read_text(encoding="utf-8"))
                yield report.index
            else:
                data = json.loads(path.read_text(encoding="utf-8"))
                if path.parent in (base / "hitl/index", base / "strategy/index", base / "fieldwork/index"):
                    index = {key: data[key] for key in empty()}
                    if not all(isinstance(v, list) for v in index.values()):
                        raise ValueError
                    for title in index["titles"]:
                        if not isinstance(title, list) or not title or not all(isinstance(v, str) for v in title):
                            raise ValueError
                    if not all(isinstance(v, str) for v in index["topics"] + index["quotes"]):
                        raise ValueError
                    yield index
                elif "brief" in data and "run" in data:
                    yield index_issue(data["brief"])
                elif "packet" in data and "connection" in data:
                    yield index_issue(dict(data["packet"]["draft"], application=data["connection"]["application"],
                                           sample=data["connection"].get("sample", {})))
                elif "draft" in data and "snapshot" in data:
                    yield index_issue(data["draft"])
                else:
                    yield index_issue(data)
        except (ValueError, TypeError, KeyError, AttributeError):
            raise ValueError("Cannot check a historical issue. No previous text was imported.") from None


def check(root, issue, priors=()):
    """Output only a count or a generic veto before publication."""
    current = index_issue(issue)
    old_quotes = set()
    count = 0
    for old in fingerprints(root, priors):
        count += 1
        if set(current["topics"]).intersection(old["topics"]):
            raise ValueError("Repeated research topic. Start another independent exploration.")
        old_quotes.update(old["quotes"])
        for new in current["titles"]:
            for previous in old["titles"]:
                if len(set(new).intersection(previous)) / len(set(new).union(previous)) >= .72:
                    raise ValueError("Repeated headline or case. Explore a different question.")
    quotes = set(current["quotes"])
    if quotes and len(quotes & old_quotes) * 2 >= len(quotes):
        raise ValueError("At least half the passages appeared before. Look for new evidence.")
    return count
