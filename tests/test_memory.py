import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.build_report import SKILL_ROOT, build_report_html
from scripts.build_ui import render_ui_html
from scripts.decision_memory import (
    add_decision, get_decision, list_decisions, render_memory, review_decision,
)
from scripts.memory import adopt
from scripts.serve import main as serve_main, make_handler


class MemoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / ".alphadiff" / "decisions"
        self.payload = {
            "date": "2025-04-18", "review_on": "2025-05-18",
            "question": "Should we sync automatically?", "decision": "Test manual sync",
            "why": "Metered connections", "expected": "Three testers can sync",
            "revisit": "Two people lose edits", "source": "notes/sync.md",
        }

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, str(SKILL_ROOT / "scripts/memory.py"), "--project", str(self.root), *args],
            text=True, capture_output=True, encoding="utf-8",
        )

    def test_due_boundary_and_project_isolation(self):
        self.assertEqual(list_decisions(self.root), [])
        self.assertFalse(self.folder.exists())
        item = add_decision(self.root, self.payload)
        self.assertEqual(item["id"], "AD-0001")
        self.assertEqual(item["reviews"], [])
        self.assertEqual(item["status"], "pending")
        self.assertFalse(list_decisions(self.root, as_of="2025-05-17", due_only=True))
        self.assertTrue(list_decisions(self.root, as_of="2025-05-18", due_only=True))
        self.assertEqual(list_decisions(self.root, search="METERED")[0]["id"], item["id"])
        other = self.root / "another"
        other.mkdir()
        self.assertEqual(list_decisions(other), [])

    def test_immutable_decision_and_ordered_reviews(self):
        key = add_decision(self.root, self.payload)["id"]
        original = self.folder / f"{key}.json"
        before = original.read_bytes()
        first = review_decision(self.root, key, {
            "date": "2025-05-15", "status": "adjust", "next_review": "2025-06-01",
            "outcome": "按钮太难找", "effort": "3h",
        })
        self.assertEqual(first["next_review"], "2025-06-01")
        self.assertFalse(get_decision(self.root, key, as_of="2025-05-18")["due"])
        self.assertTrue(list_decisions(self.root, search="太难找"))
        second = review_decision(self.root, key, {
            "date": "2025-06-01", "status": "complete", "outcome": "Three successful syncs",
        })
        self.assertEqual(original.read_bytes(), before)
        self.assertEqual(second["reviews"][0]["effort"], "3h")
        self.assertEqual(second["review_on"], "2025-05-18")
        self.assertIsNone(second["next_review"])
        self.assertEqual(len(second["reviews"]), 2)
        self.assertFalse(list_decisions(self.root, as_of="2026-03-01", due_only=True))
        with self.assertRaisesRegex(ValueError, "closed"):
            review_decision(self.root, key, {"status": "stop", "outcome": "Again"})

    def test_invalid_input_never_creates_records(self):
        for changes in ({"question": "   "}, {"why": 4}, {"review_on": "yesterday"},
                        {"review_on": "2025-04-17"}, {"date": "2025-02-29"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                add_decision(self.root, {**self.payload, **changes})
        self.assertFalse(self.folder.exists())
        for key in ("../../another", "AD-0001.review-0001", "missing", None):
            with self.assertRaises(ValueError):
                get_decision(self.root, key)

    def test_bad_reviews_never_change_the_timeline(self):
        key = add_decision(self.root, self.payload)["id"]
        base = {"status": "stop", "outcome": "No one synced", "date": "2025-05-01"}
        for patch in ({"status": "pending"}, {"status": "adjust"}, {"outcome": "  "},
                      {"date": "2025-04-01"}, {"next_review": "2025-06-01"},
                      {"status": "continue", "next_review": "2025-05-01"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                review_decision(self.root, key, {**base, **patch})
        self.assertFalse(get_decision(self.root, key)["reviews"])

    def test_stale_editor_cannot_override_review(self):
        key = add_decision(self.root, self.payload)["id"]
        review = {"version": 0, "status": "continue", "date": "2025-05-01",
                  "outcome": "One more pilot", "next_review": "2025-07-01"}
        review_decision(self.root, key, review)
        with self.assertRaisesRegex(ValueError, "newer review"):
            review_decision(self.root, key, review)
        self.assertEqual(len(get_decision(self.root, key)["reviews"]), 1)

    def test_concurrent_adds_have_distinct_ids(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: add_decision(self.root, self.payload), range(8)))
        self.assertEqual(len({r["id"] for r in results}), 8)
        self.assertEqual(len(list_decisions(self.root)), 8)

    def test_missing_or_corrupt_history_is_not_silently_reset(self):
        key = add_decision(self.root, self.payload)["id"]
        (self.folder / f"{key}.review-0002.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "sequence"):
            get_decision(self.root, key)
        (self.folder / f"{key}.json").write_text("{")
        with self.assertRaisesRegex(ValueError, "AD-0001.json"):
            list_decisions(self.root)

    def test_private_data_stays_out_of_shared_outputs(self):
        secret = "keep-private</script><script>unsafe"
        add_decision(self.root, dict(self.payload, why=secret))
        self.assertIn("*", (self.folder / ".gitignore").read_text())
        self.assertNotIn("keep-private", render_ui_html(self.root))
        self.assertNotIn("keep-private", build_report_html(self.root, demo=True).read_text(encoding="utf-8"))
        snapshot = render_memory(self.root, lang="zh")
        self.assertIn("keep-private", snapshot)
        self.assertNotIn("</script><script>unsafe", snapshot)
        self.assertIn('"live": false', snapshot)
        self.assertIn('"live": true', render_memory(self.root, live=True))

    def test_adopt_preserves_confirmed_brief_across_updates(self):
        state = self.root / ".alphadiff"
        state.mkdir()
        for name in ("report_data.json", "latest_signals.json"):
            shutil.copyfile(SKILL_ROOT / "examples" / name, state / name)
        date = (dt.date.today() + dt.timedelta(days=15)).isoformat()
        with self.assertRaisesRegex(ValueError, "focus"):
            adopt(self.root, "spec", date, "en")
        self.assertFalse(self.folder.exists())
        choice = adopt(self.root, "handoff", date, "zh")
        self.assertIn("2 小时", choice["decision"])
        self.assertIn("templates/report_app.html", choice["source"])
        self.assertNotIn("2 hours", choice["decision"])
        self.assertIn("测试一键交接", choice["decision"])
        self.assertNotIn(choice["id"], build_report_html(self.root, strict=True).read_text(encoding="utf-8"))
        (state / "report_data.json").write_text("{}")
        self.assertEqual(get_decision(self.root, choice["id"]), choice)

    def test_reject_unverified_experiment(self):
        state = self.root / ".alphadiff"
        state.mkdir()
        shutil.copyfile(SKILL_ROOT / "examples/report_data.json", state / "report_data.json")
        with self.assertRaisesRegex(ValueError, "absent from snapshot"):
            adopt(self.root, "handoff", dt.date.today().isoformat(), "en")
        self.assertFalse(self.folder.exists())

    def test_does_not_follow_storage_symlinks(self):
        target = self.root / "elsewhere"
        target.mkdir()
        try:
            (self.root / ".alphadiff").symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        with self.assertRaisesRegex(ValueError, "symlink"):
            add_decision(self.root, self.payload)
        self.assertEqual(list(target.iterdir()), [])

    def test_cli_end_to_end(self):
        args = [arg for k, v in self.payload.items() for arg in ("--" + k.replace("_", "-"), v)]
        saved = self.cli("add", *args, "--json")
        self.assertEqual(saved.returncode, 0, saved.stderr)
        key = json.loads(saved.stdout)["id"]
        due = self.cli("list", "--due", "--as-of", "2025-05-18", "--json")
        self.assertEqual(json.loads(due.stdout)[0]["id"], key)
        self.assertIn("No outcome", self.cli("show", key).stdout)
        self.assertIn("Test cancelled", self.cli("review", key, "--status", "stop",
                                                 "--outcome", "Test cancelled").stdout)
        self.assertEqual(self.cli("review", key, "--status", "stop", "--outcome", "again").returncode, 2)
        out = self.cli("export", "--lang", "zh")
        self.assertIn("Test cancelled", Path(out.stdout.strip()).read_text(encoding="utf-8"))


    def request(self, path, data=None, *, host="127.0.0.1:4173", bind="127.0.0.1"):
        """Exercise the real HTTP handler with an in-memory request, no sockets."""
        body = json.dumps(data).encode() if data is not None else b""
        verb = "POST" if body else "GET"
        headers = (f"{verb} {path} HTTP/1.0\r\nHost: {host}\r\n"
                   f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n")
        conn = Mock()
        conn.makefile.return_value = BytesIO(headers.encode() + body)
        server = Mock(server_port=4173, server_address=(bind, 4173))
        handler = make_handler(self.root)
        handler.log_message = Mock()
        handler(conn, ("127.0.0.1", 1234), server)
        response = b"".join(bytes(call.args[0]) for call in conn.sendall.call_args_list)
        head, payload = response.split(b"\r\n\r\n", 1)
        return int(head.split()[1]), payload.decode()

    def test_journal_requires_local_workbench(self):
        for setup in ({"host": "example.org"}, {"bind": "0.0.0.0"}):
            self.assertEqual(self.request("/memory", **setup)[0], 403)
            self.assertEqual(self.request("/api/memory", self.payload, **setup)[0], 403)
        self.assertFalse(self.folder.exists())

    def test_live_brief_is_checked_and_local_only(self):
        self.assertEqual(self.request("/report", host="example.org")[0], 403)
        self.assertEqual(self.request("/report")[0], 400)
        add_decision(self.root, self.payload)
        for name in ("report_data.json", "latest_signals.json"):
            shutil.copyfile(SKILL_ROOT / "examples" / name, self.root / ".alphadiff" / name)
        status, html = self.request("/report")
        self.assertEqual(status, 200)
        self.assertIn("<body data-live>", html)
        self.assertNotIn(self.payload["why"], html)
        self.assertFalse((self.root / "alphadiff-report.html").exists())
        export = build_report_html(self.root, strict=True).read_text(encoding="utf-8")
        self.assertNotIn("<body data-live>", export)
        with self.assertRaisesRegex(ValueError, "review-on"):
            adopt(self.root, "handoff", None, "en")

    def test_interactive_demo_is_disposable(self):
        def try_demo(project, args):
            self.assertTrue(args.demo)
            self.assertFalse(list_decisions(project))
            self.assertIn("handoff", render_memory(project, live=True, demo=True))
            add_decision(project, self.payload)
            return 0

        with patch.object(sys, "argv", ["serve.py", "--demo"]), patch("builtins.print"), \
                patch("scripts.serve.serve", side_effect=try_demo) as server:
            self.assertEqual(serve_main(), 0)
            self.assertFalse(server.call_args.args[0].exists())
        self.assertFalse(self.folder.exists())

    def test_demo_and_project_flags_do_not_mix(self):
        for flags in (["--project", str(self.root)], ["--host", "0.0.0.0"]):
            with self.subTest(flags=flags), patch.object(sys, "argv", ["serve.py", "--demo", *flags]), \
                    patch("sys.stderr"), self.assertRaises(SystemExit) as stop:
                serve_main()
            self.assertEqual(stop.exception.code, 2)

    def test_workbench_review_and_private_state(self):
        code, body = self.request("/api/memory", self.payload)
        self.assertEqual(code, 201)
        key = json.loads(body)["id"]
        self.assertIn(self.payload["why"], self.request("/memory")[1])
        self.assertNotIn(self.payload["why"], self.request("/api/state")[1])
        result = {"id": key, "status": "complete", "outcome": "All good"}
        self.assertEqual(self.request("/api/memory/review", result)[0], 400)
        self.assertEqual(self.request("/api/memory/review", dict(result, version=0))[0], 201)
        self.assertEqual(get_decision(self.root, key)["status"], "complete")
