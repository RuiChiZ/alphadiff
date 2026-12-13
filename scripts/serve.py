#!/usr/bin/env python3
"""Lightweight local web server for the alphadiff Dual-Mode Interactive Workbench.

Zero third-party dependencies (Python 3 stdlib http.server only).
Serves the interactive UI and provides local REST API endpoints to directly
read/write 01_brief.md, 03_product_spec.md, watchlist.yaml, diffs/diff_YYYYMMDD.md,
and trigger live GitHub + Gitee signal sync.

Usage:
  python scripts/serve.py --project /path/to/flagship
  python scripts/serve.py --project . --port 4173 --no-browser
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from build_report import render_report_html  # noqa: E402
from build_ui import build_static_ui, render_ui_html  # noqa: E402
from decision_memory import add_decision, render_memory, review_decision  # noqa: E402
from fetch_signals import collect_project_signals  # noqa: E402
from state_parser import (  # noqa: E402
    add_spec_item,
    load_project_state,
    record_triage_decision,
    save_brief,
    save_watchlist,
)


def make_handler(project_root: Path, *, demo=False):
    class AlphadiffHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            sys.stderr.write(f"[alphadiff] {self.address_string()} - {format % args}\n")

        def _send_json(self, data: Any, status: int = HTTPStatus.OK) -> None:
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str, status: int = HTTPStatus.OK) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def _read_json_body(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            return json.loads(raw) if raw.strip() else {}

        def _memory_allowed(self) -> bool:
            port = self.server.server_port
            return (
                self.server.server_address[0] == "127.0.0.1"
                and self.client_address[0] == "127.0.0.1"
                and self.headers.get("Host") in (f"localhost:{port}", f"127.0.0.1:{port}")
            )

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/memory", "/report"):
                if not self._memory_allowed():
                    self._send_json({"error": "Local access only"}, status=HTTPStatus.FORBIDDEN)
                    return
                try:
                    if path == "/report":
                        self._send_html(render_report_html(project_root, strict=True, live=True))
                    else:
                        self._send_html(render_memory(project_root, live=True, demo=demo))
                except (OSError, ValueError) as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                return
            if path in ("/", "/index.html"):
                self._send_html(render_ui_html(project_root))
                return
            if path == "/api/health":
                self._send_json({"ok": True, "app": "alphadiff-workbench", "memory": self._memory_allowed(), "project": str(project_root)})
                return
            if path == "/api/state":
                self._send_json(load_project_state(project_root))
                return
            self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            origin = self.headers.get("Origin")
            if origin and origin != f"http://{self.headers.get('Host')}":
                self._send_json({"error": "Invalid origin"}, status=HTTPStatus.FORBIDDEN)
                return
            if self.headers.get_content_type() != "application/json":
                self._send_json({"error": "Expected JSON"}, status=HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return
            try:
                body = self._read_json_body()
                if path in ("/api/memory", "/api/memory/review"):
                    if not self._memory_allowed():
                        self._send_json({"error": "Local access only"}, status=HTTPStatus.FORBIDDEN)
                        return
                    if path.endswith("/review"):
                        if "version" not in body:
                            raise ValueError("Missing review version")
                        entry = review_decision(project_root, body.get("id"), body)
                    else:
                        entry = add_decision(project_root, body)
                    self._send_json({"id": entry["id"]}, status=HTTPStatus.CREATED)
                    return
                if path == "/api/brief":
                    out = save_brief(project_root, body)
                    self._send_json({"ok": True, "file": str(out)})
                    return
                if path == "/api/watchlist":
                    out = save_watchlist(project_root, body)
                    self._send_json({"ok": True, "file": str(out)})
                    return
                if path == "/api/spec/add":
                    item = add_spec_item(
                        project_root,
                        bucket=body.get("bucket", "must_have"),
                        title=body.get("title", ""),
                        rationale=body.get("rationale", ""),
                        evidence=body.get("evidence", ""),
                        meta=body.get("meta", "P1"),
                    )
                    self._send_json({"ok": True, "item": item})
                    return
                if path == "/api/triage":
                    res = record_triage_decision(project_root, body)
                    self._send_json({"ok": True, **res})
                    return
                if path == "/api/sync":
                    signals = collect_project_signals(
                        project_root,
                        since_override=body.get("since", ""),
                        include_hn=bool(body.get("include_hn", False)),
                        update_cursor=bool(body.get("update_cursor", False)),
                    )
                    if any(t["warnings"] for t in signals["targets"]):
                        self._send_json({"error": "Partial sync. See .alphadiff/partial_signals.json"},
                                        status=HTTPStatus.BAD_GATEWAY)
                        return
                    self._send_json({"ok": True, "targets": len(signals["targets"])})
                    return
                if path == "/api/export-static":
                    out = build_static_ui(project_root)
                    self._send_json({"ok": True, "output": out.name, "path": str(out)})
                    return
                self._send_json({"error": "Unknown endpoint"}, status=HTTPStatus.NOT_FOUND)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, status=HTTPStatus.BAD_REQUEST)

    return AlphadiffHandler


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the local alphadiff Interactive Workbench.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--demo", action="store_true", help="Try the brief and journal in a temporary project")
    target.add_argument("--project", help="Path to target project directory (e.g., flagship/)")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=4173, help="Port to listen on (default: 4173)")
    start = parser.add_mutually_exclusive_group()
    start.add_argument("--report", action="store_true", help="Start with the checked project brief")
    start.add_argument("--memory", action="store_true", help="Start at the local decision journal")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the browser")
    args = parser.parse_args()

    if (args.demo or args.memory or args.report) and args.host not in ("localhost", "127.0.0.1"):
        parser.error("The demo, brief and journal require localhost or 127.0.0.1")
    if args.demo:
        with tempfile.TemporaryDirectory(prefix="alphadiff-demo-") as tmp:
            project = Path(tmp) / "AlphaDiff"
            state = project / ".alphadiff"
            state.mkdir(parents=True)
            for name in ("report_data.json", "latest_signals.json"):
                shutil.copyfile(SCRIPT_DIR.parent / "examples" / name, state / name)
            print("[alphadiff] Temporary demo. Entries disappear when this server stops.")
            return serve(project, args)
    project = Path(args.project or ".").resolve()
    project.mkdir(parents=True, exist_ok=True)
    return serve(project, args)


def serve(project_root: Path, args: argparse.Namespace) -> int:
    server = ThreadingHTTPServer((args.host, args.port), make_handler(project_root, demo=args.demo))
    route = "/memory" if args.memory else "/report" if args.report or args.demo else ""
    url = f"http://{args.host}:{server.server_port}{route}"
    print(f"[alphadiff] Workbench running at {url} for project: {project_root}")
    print("[alphadiff] Press Ctrl+C to stop.")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[alphadiff] Shutting down workbench.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
