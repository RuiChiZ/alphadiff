import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import fetch_signals as fetch
from scripts.state_parser import load_brief, save_brief, parse_watchlist_yaml, dump_watchlist_yaml


class CollectorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.watch = self.root / "watchlist.yaml"
        self.watch.write_text('targets:\n  - repo: "org/example"\n', encoding="utf-8")
        self.state = self.root / ".alphadiff"
        for method in ("_http_get_json", "_try_gh_cli_token", "fetch_hn_threads"):
            mock = patch.object(fetch, method, return_value="")
            setattr(self, method, mock.start())
            self.addCleanup(mock.stop)

    def test_scan_local_is_offline_and_masks_credentials(self):
        with patch.object(fetch.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "origin https://name:secret@example.org/repo?t=secret (push)"
            profile = fetch.collect_project_signals(self.root, scan_local_only=True)
        self.assertNotIn("secret", str(profile))
        self.assertTrue((self.state / "local_profile.json").exists())
        self.assertFalse((self.state / "latest_signals.json").exists())
        self._http_get_json.assert_not_called()
        self._try_gh_cli_token.assert_not_called()

    def test_bad_config_never_overwrites_a_snapshot(self):
        for text in ("targets:\n", "last_checked: invalid\ntargets:\n  - repo: a/b\n"):
            self.watch.write_text(text)
            with self.assertRaises(ValueError):
                fetch.collect_project_signals(self.root)
        self._http_get_json.assert_not_called()

    def test_first_seen_is_distinct_from_updated(self):
        issue = {"url": "https://example.org/1", "comments": 2}
        old = {"issues": [issue]}
        current = {"issues": [dict(issue, comments=3), {"url": "https://example.org/2"}]}
        self.assertEqual(fetch.compare_snapshots(current, None)["status"], "baseline")
        changes = fetch.compare_snapshots(current, old)
        self.assertEqual(changes["updated_issues"], [issue["url"]])
        self.assertEqual(changes["first_seen"], [{"kind": "issues", "url": "https://example.org/2"}])
        self.assertFalse(fetch.compare_snapshots(current, current)["first_seen"])

    def test_collector_retries_preserve_baseline_and_cursor(self):
        self._http_get_json.return_value = ({}, None)
        fetch.collect_project_signals(self.root)
        path = self.state / "latest_signals.json"
        original = path.read_bytes()
        watch = self.watch.read_bytes()
        self._http_get_json.return_value = (None, "HTTP 403")
        fetch.collect_project_signals(self.root, update_cursor=True)
        self.assertTrue((self.state / "partial_signals.json").exists())
        self.assertEqual(original, path.read_bytes())
        self.assertEqual(watch, self.watch.read_bytes())
        self._http_get_json.return_value = ({}, None)
        retry = fetch.collect_project_signals(self.root, update_cursor=True)
        self.assertEqual(retry["targets"][0]["changes"]["status"], "compared")
        self.assertIn(fetch.today_iso(), self.watch.read_text())
        self.fetch_hn_threads.assert_not_called()

    def test_gitee_and_github_document_and_comment_sources(self):
        def respond(url, *args, **kwargs):
            path = url.split("?")[0].rstrip("/")
            if path.endswith("/contents"):
                return ([{"name": "file"}] * 50 + [{"name": "package.json"}], None)
            if path.endswith("/package.json"):
                raw = json.dumps({"dependencies": {"demo": "1"}}).encode()
                return {"content": base64.b64encode(raw).decode(), "html_url": "https://example.org/package"}, None
            if path.endswith("/issues"):
                items = [{"number": 1, "comments": 1, "html_url": "https://example.org/issue"}]
                return ({"items": items} if "/search/" in path else items), None
            if path.endswith("/comments"):
                return [{"html_url": "https://example.org/comment", "body": "feedback"}], None
            return [], None

        self._http_get_json.side_effect = respond
        for collect in (fetch.fetch_github_target, fetch.fetch_gitee_target):
            target = collect({"repo": "org/test"}, "2026-01-01")
            self.assertEqual(target["tech_stack"]["package.json"], ["demo@1"])
            self.assertEqual(target["documents"][0]["name"], "package.json")
            self.assertEqual(target["issues"][0]["top_comments"][0]["url"], "https://example.org/comment")

    def test_tokens_are_not_sent_to_custom_api_hosts(self):
        self._http_get_json.return_value = (None, "HTTP 403")
        target = {"repo": "org/repo", "api_base": "https://example.org"}
        fetch.fetch_github_target(target, "", "secret")
        fetch.fetch_gitee_target(target, "", "secret")
        self.assertNotIn("secret", str(self._http_get_json.call_args_list))

    def test_pyproject_ignores_tool_settings(self):
        source = '[project]\ndependencies = ["click", "rich"]\n[tool.pytest]\nargs = [\n"-v"\n]'
        self.assertEqual(fetch._extract_dependencies_from_manifest("pyproject.toml", source), ["click", "rich"])

    def test_watchlist_round_trip_and_unconfirmed_brief(self):
        config = parse_watchlist_yaml("targets:\n  - url: https://gitee.com/org/one.git\n")
        config["targets"][0]["notes"] = 'a "quote"'
        target = parse_watchlist_yaml(dump_watchlist_yaml(config))["targets"][0]
        self.assertEqual((target["platform"], target["repo"], target["notes"]), ("gitee", "org/one", 'a "quote"'))
        (self.root / "01_brief.md").write_text("- **Status**: Unconfirmed\n")
        self.assertFalse(load_brief(self.root)["confirmed"])

    def test_budget_survives_workbench_edits(self):
        save_brief(self.root, {"decision": "Try offline?", "time_budget": "2h"})
        brief = load_brief(self.root)
        self.assertEqual((brief["decision"], brief["time_budget"]), ("Try offline?", "2h"))
        self.assertFalse(brief["confirmed"])
        save_brief(self.root, {"confirmed": True})
        brief = load_brief(self.root)
        self.assertTrue(brief["confirmed"])
        self.assertEqual(brief["time_budget"], "")
