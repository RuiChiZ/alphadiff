#!/usr/bin/env python3
"""Build a standalone, zero-dependency interactive HTML workbench (`alphadiff-ui.html`).

Works 100% offline when opened directly in a browser or WorkBuddy preview (Static Mode),
and automatically upgrades to Live Auto-Write Mode when served via `scripts/serve.py`.

Usage:
  python scripts/build_ui.py --project /path/to/flagship
  python scripts/build_ui.py --project . --out alphadiff-ui.html
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from state_parser import load_project_state  # noqa: E402

TEMPLATE_PATH = SKILL_ROOT / "templates" / "ui_app.html"
PLACEHOLDER = "/*__EMBEDDED_STATE__*/ {}"


def render_ui_html(project_root: Path) -> str:
    state = load_project_state(project_root)
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    # Escape closing script tags safely inside embedded JSON
    safe_json = json.dumps(state, ensure_ascii=False).replace("</", "<\\/")
    if PLACEHOLDER not in template:
        raise RuntimeError(f"Placeholder {PLACEHOLDER!r} missing from {TEMPLATE_PATH}")
    return template.replace(PLACEHOLDER, safe_json, 1)


def build_static_ui(project_root: Path, output_name: str = "alphadiff-ui.html") -> Path:
    html = render_ui_html(project_root)
    out_path = project_root / output_name
    out_path.write_text(html, encoding="utf-8")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile alphadiff Markdown/YAML/JSON state into interactive HTML.")
    parser.add_argument("--project", default=".", help="Path to target project directory (e.g., flagship/)")
    parser.add_argument("--out", default="alphadiff-ui.html", help="Output HTML filename inside project directory")
    args = parser.parse_args()

    project_root = Path(args.project).resolve()
    out_path = build_static_ui(project_root, args.out)
    print(f"[alphadiff] Built interactive workbench: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
