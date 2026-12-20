"""Small product map from selected user-facing files, without issue trackers or history."""
from __future__ import annotations

from pathlib import Path
import re

if __package__:
    from .inspiration import group, prose
else:
    from inspiration import group, prose

PRIVATE = re.compile(r"(?:^|[_.\-/])(?:debug|logs?|trace|tickets?|backlog|issues?|history|roadmap|"
                     r"alphadiff|changelog|incidents?|test[s]?|fixtures?|secrets?|credentials?|coverage|"
                     r"node_modules|venv|dist|build|target|vendor|out|tmp)(?:$|[_.\-/])|调试|日志|排障", re.I)
TRACE = re.compile(r"Traceback \(most recent call|\b(?:TAPD|BUG)[-# ]?\d+|"
                   r"(?:^|\s)(?:DEBUG|ERROR)[:\s]|/workspace/|\.py:\d+|调试日志|调试记录|调用栈|待修复", re.I)
SURFACE = re.compile("readme|nav|routes?|menu|sidebar|layout|welcome|onboard|home|features?|overview|"
                     "product|getting.started|guide|workflow|entry|pages?|commands?|usage|help|quickstart|"
                     "产品|首页|使用|功能|导航|快速开始", re.I)
SUFFIXES = set(".md .mdx .rst .txt .html .js .jsx .ts .tsx .vue .svelte .dart .swift .kt .py .rs .go "
               ".json .toml .yaml .yml .erb .php .rb .cs .java .mjs .xml .astro .scala".split())


def fields(obj, **limits):
    out = {key: prose(obj, key, size) for key, size in limits.items()}
    if any(TRACE.search(v) for v in out.values()):
        raise ValueError("Remove debugging and task history from product copy")
    return out


def allowed(path):
    return bool(path.parts and not path.is_absolute() and not PRIVATE.search(path.as_posix())
                and all(not part.startswith(".") for part in path.parts))


def surfaces(root):
    """Suggest filenames only. Do not bulk-ingest potentially mixed-purpose files."""
    pending = [root]
    found = []
    for _ in range(350):
        if not pending:
            break
        folder = pending.pop(0)
        for p in sorted(folder.iterdir()):
            rel = p.relative_to(root)
            if not allowed(rel) or p.is_symlink():
                continue
            if p.is_dir() and len(rel.parts) <= 6:
                pending.append(p)
            elif p.is_file() and p.suffix.lower() in SUFFIXES and SURFACE.search(p.name):
                found.append(rel.as_posix())
    return sorted(found, key=lambda name: (name.count("/"), name))[:90]


def locate_example(root, item, overview=None):
    path = Path(overview.name) if overview else Path(prose(item, "path", 240))
    if not allowed(path) or path.suffix.lower() not in SUFFIXES:
        raise ValueError("Use current product files only")
    source = overview or root.resolve() / path
    if ((root and source.resolve() != source.absolute()) or source.is_symlink()
            or not source.is_file() or source.stat().st_size > 1024 * 1024):
        raise ValueError("Expected a local product file up to 1 MiB")
    quote = fields(item, quote=220)["quote"]
    text = source.read_text(encoding="utf-8")
    match = re.search(r"\s+".join(re.escape(word) for word in quote.split()), text)
    if len(quote) < 2 or not match:
        raise ValueError("Product evidence does not match the current file")
    first = 1 + text.count("\n", 0, match.start())
    last = first + match.group().count("\n")
    return path.as_posix(), first, last


def verify_example(root, item, overview=None):
    # Do not archive or render the path or raw excerpt.
    return locate_example(root, item, overview)[0]


def profile(data, root=None, overview=None):
    if overview and (root or overview.suffix.lower() != ".md"):
        raise ValueError("Use a single Markdown product overview or a repository")
    mode = "repository" if root else "overview" if overview else "partial"
    keys = {"name", "task"}
    if root or overview:
        keys.add("quote")
    if root:
        keys.add("path")
    if not isinstance(data, dict) or set(data) != {"name","audience","purpose","areas","basis","unknowns"}:
        raise ValueError("Map the product, audience, areas, basis and unknowns first")
    result = fields(data, name=65, audience=140, purpose=230, basis=230, unknowns=250)
    areas, paths = {}, set()
    for item in group(data, "areas", 1, 16):
        row = fields(item, name=70, task=190)
        if row["name"] in areas:
            raise ValueError("Give each area a distinct name")
        if set(item) != keys:
            raise ValueError("Expected area fields: " + ", ".join(sorted(keys)))
        if root or overview:
            paths.add(verify_example(root, item, overview))
        areas[row["name"]] = row["task"]
    return dict(result, areas=areas, mode=mode, verified_files=len(paths))
