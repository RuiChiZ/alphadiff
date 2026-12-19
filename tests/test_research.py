"""Exercise the product issue from collection to offline replay, with no external requests."""
import base64
import copy
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research
from build_report import build_report_html
from issue import check_issue
from render_issue import source_link

ICON = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII=")


def example(name):
    return json.loads((ROOT / "examples" / name).read_text(encoding="utf-8"))


class Research(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = example("research-plan.json")
        self.run = research.collect(self.root, self.plan, self.fail)
        self.story = example("issue.json")
        self.story["run_id"] = self.run["run_id"]
        self.path = self.root / "draft.json"

    def publish(self):
        self.path.write_text(json.dumps(self.story), encoding="utf-8")
        return build_report_html(self.root, issue_path=self.path).read_text(encoding="utf-8")

    def test_html_extract_and_rank_same_site_without_publishing_search_terms(self):
        plan = copy.deepcopy(self.plan)
        seed = plan["products"][0]["sources"][0]
        seed.pop("excerpt")
        plan.update(name="internal project", terms=["local phrase", "reports"])
        requests = []

        def get(url):
            requests.append(url)
            return (b"""<title>Guide</title><style>.secret{}</style><script>ignore()</script>
                        <p>Compare two entries &amp; open the earlier one.</p>
                        <a href="/reports">local phrase</a><a href="https://other.org">reports</a>
                        <a href="/releases?secret=x">reports</a><a href="/guide">Reports</a>""", "text/html")

        run = research.collect(self.root, plan, get)
        self.assertEqual(requests, [seed["url"]])
        source = run["sources"]["obsidian/links"]
        self.assertIn("entries & open", source["text"])
        self.assertNotIn("ignore()", source["text"])
        self.assertNotIn("secret", source["text"])
        self.assertEqual([item["score"] for item in source["leads"]], [2, 1])
        self.assertTrue(source["leads"][0]["url"].endswith("/reports"))

    def test_publisher_reference_excludes_artifacts(self):
        url = "https://pypi.org/pypi/example/1.2/json"
        passage = "One package with an example feature of interest to a researcher."
        body = json.dumps({"info": {"description": passage}, "urls": ["https://private.example"]})
        result = research.extract(url, "reference", body.encode(), "application/json", [])
        self.assertEqual(passage, result["text"])
        self.assertEqual(source_link(url), "https://pypi.org/project/example/1.2/")
        self.assertEqual(source_link("https://raw.githubusercontent.com/org/repo/main/a.md"),
                         "https://github.com/org/repo/blob/main/a.md")

    def test_no_private_or_non_https_targets(self):
        for url in ["http://a.org", "javascript:abc", "https://127.0.0.1/a",
                    "https://user@a.org", "https://a.org:99/", "https://host.local",
                    "https://localhost/a", "https://a.org/?key=secret", "https://[::1]"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                research.public_url(url)
        with patch("research.getproxies", return_value={}), patch(
                "research.socket.getaddrinfo", return_value=[(0, 0, 0, "", ("192.168.0.2", 443))]):
            with self.assertRaises(ValueError):
                research.check_host("https://test.org/")
        redirect = research.PublicRedirect()
        with self.assertRaises(ValueError):
            redirect.redirect_request(research.Request("https://test.org/"), None, 302, "", {},
                                      "https://elsewhere.org/news")

    def test_no_contact_before_entire_plan_is_validated(self):
        self.plan["products"][1]["sources"][0]["url"] = "https://host.local/page"
        self.plan["products"][0]["sources"][0].pop("excerpt")
        with self.assertRaises(ValueError):
            research.collect(self.root, self.plan, self.fail)
        self.assertEqual(research.latest_id(self.root), self.run["run_id"])

    def test_archive_run_and_legacy_workflows(self):
        initial = self.publish()
        self.assertIn("Supplied", initial)
        self.assertIn("v0.6", initial)
        # The bundled example was rendered on its original collection date.
        def without_dates(html):
            return re.sub(r"\d{4}-\d{2}-\d{2}", "DATE", html)
        self.assertEqual(without_dates(initial), without_dates((ROOT / "examples/field-notes.html").read_text()))
        self.assertEqual(initial, build_report_html(self.root).read_text())
        self.assertEqual(initial, build_report_html(self.root, run_id=self.run["run_id"]).read_text())
        refs = re.findall('href="#(.*?)"', initial)
        self.assertTrue(refs)
        for anchor in refs:
            self.assertIn(f'id="{anchor}"', initial)
        self.assertIn('name="app"', initial)
        self.assertIn('name="cover"', initial)
        self.assertNotIn('id="repo-theme"', initial)
        for params in ({"issue_path": self.path, "mode": "review"}, {"issue_path": self.path, "legacy": True},
                       {"issue_path": self.path, "ideas_path": self.path}, {"run_id": "../old", "mode": "research"}):
            with self.assertRaises(ValueError):
                build_report_html(self.root, **params)

    def test_snapshot_local_and_not_an_older_report(self):
        self.publish()
        again = research.collect(self.root, self.plan, self.fail)
        self.assertEqual(again["previous"], self.run["run_id"])
        self.assertTrue(all(p["state"] == "unchanged" for p in again["sources"].values()))
        with self.assertRaisesRegex(ValueError, "run_id"):
            self.publish()
        with self.assertRaisesRegex(ValueError, "Write an issue"):
            build_report_html(self.root)
        self.story["run_id"] = again["run_id"]
        with self.assertRaisesRegex(ValueError, "earlier issues"):
            self.publish()
        self.assertIn("Daybook", build_report_html(self.root, run_id=self.run["run_id"]).read_text())

    def test_incomplete_documents_keep_coverage_and_history(self):
        seed = self.plan["products"][0]["sources"][0]
        old = seed.pop("excerpt")

        def bad(url):
            raise HTTPError(url, 403, "untrusted error", None, None)

        fail = research.collect(self.root, self.plan, bad)
        self.assertEqual(fail["catalog"], self.run["catalog"])
        self.assertNotIn("untrusted error", str(fail))
        self.story["run_id"] = fail["run_id"]
        with self.assertRaisesRegex(ValueError, "Unavailable"):
            self.publish()
        seed["excerpt"] = old + " A new passage."
        self.plan["products"][0]["sources"].append({"id": "gone", "kind": "release",
                                                   "url": "https://example.org/gone"})
        changed = research.collect(self.root, self.plan, bad)
        self.assertEqual(changed["sources"]["obsidian/links"]["state"], "updated")
        self.story["run_id"] = changed["run_id"]
        self.assertIn("Partial coverage", self.publish())

    def test_fact_scoped_to_product_and_quote(self):
        evidence = self.story["cases"][0]["facts"][0]["evidence"]
        for ref in ({"source": "missing", "quote": "Not a real claim."},
                    {"source": "obsidian/links", "quote": "Not a real claim."},
                    self.story["cases"][1]["facts"][0]["evidence"][0]):
            evidence[0] = ref
            with self.assertRaises(ValueError):
                check_issue(self.run, self.story)

    def test_requires_commercial_peer_cross_field_and_valid_citations(self):
        for field, value in (("commercial", False), ("role", "cross")):
            data = copy.deepcopy(self.run)
            data["products"]["obsidian"][field] = value
            with self.assertRaisesRegex(ValueError, "commercial peer"):
                check_issue(data, self.story)
        self.run["sources"]["obsidian/links"]["kind"] = "readme"
        with self.assertRaisesRegex(ValueError, "first-party"):
            check_issue(self.run, self.story)

    def test_patterns_and_choices(self):
        self.story["patterns"][0]["products"] = ["obsidian", "obsidian"]
        with self.assertRaisesRegex(ValueError, "distinct featured"):
            self.publish()
        self.story["patterns"][0]["products"] = ["obsidian", "datadog"]
        options = self.story["application"]["demo"]["options"]
        options[0]["outcome"] = options[1]["outcome"]
        with self.assertRaisesRegex(ValueError, "distinct choices"):
            self.publish()

    def test_screenshot_is_local_and_cannot_replace_evidence(self):
        self.plan["products"][0]["sources"].append(
            {"id":"image", "url":"https://example.org/ui.png", "kind":"screenshot"})
        run = research.collect(self.root, self.plan, lambda url: (ICON, "image/png"))
        self.story["run_id"] = run["run_id"]
        card = self.story["cases"][0]
        card["exhibit"].pop("rows")
        card["exhibit"]["image"] = "obsidian/image"
        result = self.publish()
        self.assertIn('src="data:image/png;base64,', result)
        self.assertNotIn('src="https://', result)
        card["facts"][0]["evidence"][0]["source"] = "obsidian/image"
        with self.assertRaisesRegex(ValueError, "text evidence"):
            self.publish()
        for bad in (b"<svg/>", b"abc", ICON + b"trailing bytes"):
            with self.assertRaises(ValueError):
                research.png(bad)

    def test_no_executable_content_and_theme(self):
        self.story["headline"] = "</title><script>bad()</script>"
        initial = self.publish()
        self.assertNotIn("<script>bad()", initial)
        self.assertIn("&lt;script&gt;", initial)
        (self.root / "manifest.json").write_text('{"theme_color":"#ac2277"}')
        result = build_report_html(self.root, theme="auto", lang="zh").read_text()
        self.assertIn('id="repo-theme" type="checkbox" checked', result)
        self.assertIn("--accent:#ac2277", result)
        self.assertIn("本期发现", result)
        self.assertIn("直接看Daybook案例", result)


if __name__ == "__main__":
    unittest.main()
