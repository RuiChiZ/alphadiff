"""Offline regression suite for the actual CLI pipeline. No forge credentials required."""
import base64
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_signals as fetch
import history
from build_report import build_report_html
from review import compile_review, validate
from state_parser import load_watchlist


def encoded(s):
    return {"content": base64.b64encode(s.encode()).decode(), "html_url": "https://example.com/docs"}


class Pipeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.watchlist = self.root / "watchlist.yaml"
        self.watchlist.write_text("""project:
  name: "tool"
last_checked: "2020-01-01"
targets:
  - name: "Demo"
    repo: "org/tool"
    platform: "github"
""")
        (self.root / "main.py").write_text("# test\ndef start():\n    pass\n")
        self.issue = {"number": 1, "title": "Feature request", "state": "open",
                      "body": "Please support offline mode", "comments": 1}
        self.comment = "An alternative exists today"
        self.readme = "Offline mode is an extension"
        self.issues = [self.issue]
        self.commits = [{"sha": "a" * 40, "commit": {"message": "feat: preview"}}]
        self.manifest = "pkg==1"
        self.notes = "Initial release"
        self.errors = set()
        self.stories = []
        for mock in (patch.object(fetch, "_http_get_json", self.request),
                     patch.object(fetch, "_try_gh_cli_token", return_value="")):
            mock.start()
            self.addCleanup(mock.stop)

    def request(self, url, *args, **kwargs):
        u = urlsplit(url)
        path = u.path.removeprefix("/api/v5").removeprefix("/repos/org/tool")
        if u.hostname in self.errors or path in self.errors:
            return None, "HTTP 403"
        if path == "/commits":
            return (self.commits if parse_qs(u.query)["page"] == ["1"] else []), None
        return {
            "": {"stargazers_count": 7},
            "/readme": encoded(self.readme),
            "/contents": [{"name": "requirements.txt"}],
            "/contents/": [{"name": "requirements.txt"}],
            "/contents/requirements.txt": encoded(self.manifest),
            "/search/issues": {"items": self.issues},
            "/issues": self.issues,
            "/issues/1": self.issue,
            "/issues/1/comments": [{"body": self.comment, "user": {"login": "owner"}}],
            "/releases": [{"tag_name": "v1", "body": self.notes}],
            "/pulls": [],
            "/api/v1/search": {"hits": self.stories},
        }[path], None

    def collect(self, **options):
        return fetch.collect_project_signals(self.root, **options)

    def test_repeat_has_no_events_and_distinct_snapshots(self):
        a = self.collect()
        self.issue.update(reactions={"+1": 23}, updated_at="2024-05-01")
        b = self.collect()
        self.assertEqual(5, a["summary"]["baseline"])
        self.assertEqual(a["run_id"], b["previous_run"])
        self.assertEqual(5, b["summary"]["unchanged"])
        self.assertEqual([], b["sources"]["github:org/tool"]["events"])
        self.assertEqual(2, len(list((self.root / ".alphadiff/runs").glob("*.json"))))

    def test_close_reopen_edit_discussion_and_shallow_scan(self):
        self.collect()
        self.issues = []
        self.issue["state"] = "closed"
        change = self.collect()["sources"]["github:org/tool"]["events"]
        self.assertEqual({"state": ["open", "closed"]}, change[0]["changes"])
        self.issue["state"] = "open"
        self.assertEqual(1, self.collect()["summary"]["changed"])
        self.assertEqual(0, self.collect(deep=False)["summary"]["changed"])
        self.comment = "Updated by maintainer"
        self.assertIn("discussion", self.collect()["sources"]["github:org/tool"]["events"][0]["changes"])
        self.assertEqual(0, self.collect()["summary"]["changed"])

    def test_pagination_and_date_overlap(self):
        self.commits = [{"sha": f"{n:040x}", "commit": {"message": "feat: example"}}
                        for n in range(100)]
        with patch.object(fetch, "_http_get_json", wraps=self.request) as api:
            data = self.collect(update_cursor=True)
        self.assertTrue(any("page=2" in call.args[0] for call in api.call_args_list))
        self.assertEqual(104, data["summary"]["baseline"])
        again = self.collect(update_cursor=True)
        self.assertEqual(data["date"], again["targets"][0]["since"])
        self.assertEqual(104, again["summary"]["unchanged"])

    def test_comment_permalink_and_author_come_from_collector(self):
        a = self.collect()
        comment = a["targets"][0]["issues"][0]["top_comments"][0]
        comment["url"] = "https://example.com/issue/1#comment"
        review = self.review(a)
        review["decisions"][0]["counter"][0]["quote"] = self.comment
        verified = validate(self.root, a, review)[0]["counter"][0]
        self.assertEqual("owner", verified["author"])
        self.assertEqual(comment["url"], verified["url"])

    def test_legacy_migration_preserves_data(self):
        path = self.root / ".alphadiff/latest_signals.json"
        path.parent.mkdir()
        old = '{"schema_version":"0.3","targets":[]}'
        path.write_text(old)
        data = self.collect()
        self.assertEqual(5, data["summary"]["baseline"])
        self.assertEqual(old, next((path.parent / "runs").glob("legacy-*")).read_text())

    def test_new_commit_full_sha_and_material_edits(self):
        self.collect()
        self.commits.append({"sha": "a" * 39 + "b", "commit": {"message": "feat: new"}})
        self.readme += "!"
        self.manifest = "pkg==2"
        self.notes = "Patched"
        result = self.collect()
        self.assertEqual(1, result["summary"]["new"])
        self.assertEqual(3, result["summary"]["changed"])
        self.commits = []
        self.assertEqual(0, self.collect()["summary"]["changed"])

    def test_hn_failed_empty_and_success_have_distinct_status(self):
        self.errors.add("hn.algolia.com")
        failed = self.collect(update_cursor=True)
        hn = "hn:github:org/tool"
        self.assertEqual("failed", failed["sources"][hn]["status"])
        target = load_watchlist(self.root)["targets"][0]
        self.assertEqual("2020-01-01", target["hn_checked"])
        self.assertEqual(failed["date"], target["last_checked"])
        self.errors.clear()
        empty = self.collect()
        self.assertEqual("ok", empty["sources"][hn]["status"])
        self.assertEqual(0, empty["sources"][hn]["observed"])
        self.stories = [{"title": "Building offline tools", "objectID": "123", "points": 27}]
        self.assertEqual(1, self.collect()["summary"]["new"])
        self.stories[0]["points"] = 80
        self.assertEqual(0, self.collect()["summary"]["changed"])

    def test_failed_read_does_not_commit_partial_evidence_or_move_cursor(self):
        a = self.collect(include_hn=False)
        old = self.watchlist.read_text()
        self.readme = "Changed offline behavior"
        self.errors.add("/issues/1/comments")
        b = self.collect(update_cursor=True, include_hn=False)
        self.assertEqual(old, self.watchlist.read_text())
        source = b["sources"]["github:org/tool"]
        self.assertEqual(a["run_id"], source["last_success"])
        self.assertEqual([], source["events"])
        self.assertEqual({}, history.evidence(b))
        self.assertIn("HTTP 403", build_report_html(self.root).read_text())
        self.errors.clear()
        self.assertEqual(1, self.collect()["summary"]["changed"])

    def test_one_unavailable_forge_preserves_independent_cursors(self):
        with self.watchlist.open("a") as out:
            out.write('  - name: "Mirror"\n    platform: "gitee"\n    repo: "org/tool"\n    issues: "1"\n')
        self.errors.add("api.github.com")
        data = self.collect(update_cursor=True, include_hn=False)
        wl = load_watchlist(self.root)
        self.assertEqual("2020-01-01", wl["last_checked"])
        self.assertEqual(data["date"], wl["targets"][1]["last_checked"])
        self.assertEqual("1", wl["targets"][1]["issues"])
        self.assertEqual("ok", data["sources"]["gitee:org/tool"]["status"])
        self.assertEqual("failed", data["sources"]["github:org/tool"]["status"])
        self.errors.clear()
        self.issue["state"] = "closed"
        self.issues = []
        self.assertEqual(1, self.collect()["summary"]["changed"])

    def test_local_scan_offline_and_history_untouched(self):
        data = self.collect()
        with patch.object(fetch, "_http_get_json", side_effect=AssertionError):
            self.collect(scan_local_only=True)
        self.assertEqual(data, history.read_latest(self.root))

    def test_publication_error_prevents_cursor_write(self):
        old = self.watchlist.read_bytes()
        with patch.object(history, "atomic_write", side_effect=OSError):
            with self.assertRaises(OSError):
                self.collect(update_cursor=True)
        self.assertEqual(old, self.watchlist.read_bytes())
        self.collect()

    def test_no_silent_reset_after_corrupt_latest(self):
        self.collect()
        (self.root / ".alphadiff/latest_signals.json").write_text("{")
        with self.assertRaises(ValueError):
            self.collect()

    def review(self, snapshot):
        return {"run_id": snapshot["run_id"], "decisions": [{
            "id": "D1", "title": "Check <script>alert(1)</script>", "prior": "No offline mode",
            "verdict": "revise", "confidence": "medium", "rationale": "An add-on exists",
            "unknown": "Does it work?", "action": "Test a fresh install",
            "support": [{"id": "github:org/tool/readme", "quote": self.readme, "reason": "Documented"}],
            "counter": [{"id": "github:org/tool/issue/1", "quote": "Please support offline mode",
                         "reason": "User still needs support"}],
            "local": [{"path": "main.py", "anchor": "def start()", "finding": "Entry point"}],
            "acceptance": ["Starts without network access"],
        }]}

    def test_verified_render_escape_review_archive_and_no_stale_replay(self):
        a = self.collect()
        path = self.root / "decision.json"
        path.write_text(json.dumps(self.review(a)))
        html = build_report_html(self.root, review_path=path).read_text()
        self.assertNotIn("<script>", html)
        self.assertIn("main.py:2", html)
        self.assertIn("Starts without network", html)
        self.assertEqual(html, build_report_html(self.root).read_text())
        self.collect()
        again = build_report_html(self.root).read_text()
        self.assertEqual(html, build_report_html(self.root, run_id=a["run_id"]).read_text())
        with self.assertRaises(ValueError):
            build_report_html(self.root, run_id="../outside")
        self.assertNotIn("main.py:2", again)
        self.assertIn("No changes", again)
        with self.assertRaises(ValueError):
            compile_review(self.root, history.read_latest(self.root), path)

    def test_changed_evidence_identifies_affected_prior_decision(self):
        a = self.collect()
        path = self.root / "review.json"
        path.write_text(json.dumps(self.review(a)))
        compile_review(self.root, a, path)
        self.assertEqual([], self.collect()["recheck"])
        self.readme = "Offline mode is built in"
        b = self.collect()
        self.assertEqual("D1", b["recheck"][0]["decision"])
        self.assertFalse(b["recheck"][0]["quote_present"])
        html = build_report_html(self.root).read_text()
        self.assertIn("Quote absent from this sample", html)
        self.assertNotIn("Starts without network", html)
        self.assertEqual([], self.collect()["recheck"])

    def test_decisions_need_changed_evidence_on_rerun(self):
        self.collect()
        b = self.collect()
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            validate(self.root, b, self.review(b))

    def test_missing_fabricated_or_unsafe_evidence_rejected(self):
        a = self.collect()
        for key in ("confidence", "rationale", "local", "action", "support", "counter", "acceptance"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                review = self.review(a)
                del review["decisions"][0][key]
                validate(self.root, a, review)
        for field, key, value in [
            ("local", "path", "../outside.py"), ("local", "anchor", "not here"),
            ("counter", "quote", "fictional quote"), ("support", "id", "fake/repo")]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                review = self.review(a)
                review["decisions"][0][field][0][key] = value
                validate(self.root, a, review)

    def test_missing_counter_requires_explicit_uncertainty(self):
        a = self.collect()
        review = self.review(a)
        d = review["decisions"][0]
        d.update(counter=[], search_gap="No other evidence in the release notes")
        with self.assertRaises(ValueError):
            validate(self.root, a, review)
        d.update(confidence="low", verdict="investigate")
        self.assertEqual("investigate", validate(self.root, a, review)[0]["verdict"])


if __name__ == "__main__":
    unittest.main()
