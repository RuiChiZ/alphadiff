"""Offline coverage for the v0.5 research, writing and publication workflow."""
import base64
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, unquote_plus, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import discover
from build_report import build_report_html
from inspiration import check_story, compile_story

PASSAGE = "Save the current selection. Revisit it on your next trip."
PAGE = {"id": "radio", "kind": "cross", "title": "Station", "area": "radio",
        "url": "https://example.org/help", "text": "Pick a track and start your own station."}


def cite(key):
    return {"source": key, "quote": "Save the current selection.", "product": key,
            "observation": "Visitors can keep their place."}


def draft(run):
    return {"run_id": run["run_id"], "headline": "Pick it up again", "why": "Save a choice",
            "scope": "A study", "focus": "Start with a single page", "peers": [cite("team/peer1")],
            "ideas": [{"id": "revisit", "title": "A personal reading list", "moment": "Back on the train",
                       "origins": [cite("team/other1")], "transfer": "Reopen the saved page",
                       "fit": "Readers already save items", "experiment": "Hand out bookmarks",
                       "risk": "Noisy", "demo": {"scene": "Article", "prompt": "Keep going?",
                       "options": [{"label": "Read", "result": "Resume"},
                                   {"label": "Later", "result": "Save for next time"}]}}]}


class Discovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.brief = {"name": "PrivateCo", "job": "Secret new deadline", "public_queries": ["peer"]}
        self.calls = []
        self.blob = "version1"

    def get(self, path):
        self.calls.append(unquote_plus(path))
        if path.startswith("search/"):
            query = parse_qs(urlsplit(path).query)["q"][0]
            name = "peer" if query.startswith("peer ") else "other"
            return {"items": [{"full_name": "org/private", "private": True},
                              {"full_name": "org/awesome-list"}, {"full_name": "org/gone", "archived": True},
                              {"full_name": "org/copied", "fork": True}, None] + [
                                  {"full_name": f"Team/{name}{n}", "description": "<script>bad()</script>"}
                                  for n in range(1, 6)]}, None
        self.assertTrue(path.startswith("repos/Team/"))
        return {"content": base64.b64encode(PASSAGE.encode()).decode(), "sha": self.blob}, None

    def scan(self, **kwargs):
        return discover.discover(self.root, self.brief, breadth=2, get=self.get, **kwargs)

    def write(self, story):
        path = self.root / "draft.json"
        path.write_text(json.dumps(story))
        return path

    def test_no_watchlist_and_local_text_stays_local(self):
        (self.root / "README.md").write_text("PrivateCo 教育 Secret 内部学习和复盘工具")
        run = discover.discover(self.root, {}, breadth=2, get=self.get)
        self.assertEqual(run["probes"][1]["area"], "learning")
        self.assertIn('"learning platform"', self.calls[0])
        self.assertIn("is:public", self.calls[0])
        self.scan()
        for call in self.calls:
            for secret in ("Secret", "PrivateCo", "内部", "deadline"):
                self.assertNotIn(secret, call)

    def test_explicit_analogies_and_unknown_market(self):
        with self.assertRaisesRegex(ValueError, "public_queries"):
            discover.plan({}, "unrecognized")
        for bad in (["foo\nbar"], ["a", "A"], [""]):
            with self.assertRaises(ValueError):
                discover.plan({"public_queries": bad})
        analogy = {"area": "sport", "query": "training logs", "question": "What if we practiced?"}
        plan = discover.plan(dict(self.brief, analogies=[analogy]), breadth=2)
        self.assertEqual([item["area"] for item in plan], ["direct", "sport", "monitoring"])

    def test_return_run_reserves_room_for_unread_products(self):
        first = self.scan()
        self.assertEqual(len(first["products"]), 6)
        self.assertEqual(first["probes"][0]["selected"], ["team/peer1", "team/peer2"])
        second = self.scan()
        self.assertEqual(second["probes"][0]["selected"], ["team/peer1", "team/peer3"])
        self.assertEqual(second["products"]["team/peer1"]["state"], "unchanged")
        self.assertEqual(second["products"]["team/peer3"]["state"], "first")
        third = self.scan(expand=True)
        self.assertEqual(third["probes"][0]["selected"], ["team/peer4", "team/peer5"])
        self.assertNotEqual(third["probes"][1]["area"], first["probes"][1]["area"])
        self.assertEqual(discover.load(self.root, first["run_id"]), first)
        self.assertEqual(discover.load(self.root), third)

    def test_failure_does_not_forget_previous_state(self):
        first = self.scan(per_search=1)
        failed = discover.discover(self.root, self.brief, get=lambda _: (None, "HTTP 403"))
        self.assertFalse(failed["products"])
        self.assertEqual(first["catalog"], failed["catalog"])
        view = build_report_html(self.root).read_text()
        self.assertIn("Insufficient coverage", view)
        self.assertIn("HTTP 403", view)
        self.assertNotIn("Team/", view)
        self.assertEqual(self.scan()["products"]["team/peer1"]["state"], "unchanged")
        self.blob = "version2"
        self.assertEqual(self.scan()["products"]["team/peer1"]["state"], "updated")

    def test_skip_missing_readme_and_report_partial_coverage(self):
        def partial(path):
            if path.endswith("peer1/readme"):
                return None, "HTTP 404"
            return self.get(path)
        run = discover.discover(self.root, self.brief, get=partial)
        self.assertNotIn("team/peer1", run["products"])
        self.assertIn("team/peer2", run["products"])
        self.assertIn("Partial coverage", build_report_html(self.root).read_text())

    def test_concurrent_publication_keeps_winner(self):
        def race(path):
            if not self.calls:
                self.scan()
            return self.get(path)
        with self.assertRaisesRegex(ValueError, "finished first"):
            discover.discover(self.root, self.brief, get=race)
        self.assertEqual(len(discover.load(self.root)["probes"]), 3)

    def test_leads_only_never_invent_a_story(self):
        self.scan(per_search=1)
        prior = build_report_html(self.root).read_text()
        self.assertIn("Research leads only", prior)
        self.assertNotIn("<article", prior)
        self.assertNotIn("<script>", prior)
        self.assertIn("&lt;script&gt;", prior)
        self.scan(per_search=1)
        self.assertIn("No changes in the sample", build_report_html(self.root).read_text())

    def test_citation_requires_source_quote_and_matching_role(self):
        run = self.scan()
        for changes in ({"source": "other/unseen"}, {"quote": "Unfounded quotation"},
                        {"quote": "Save"}, {"source": "team/peer1"}):
            story = draft(run)
            story["ideas"][0]["origins"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check_story(run, story)
        story = draft(run)
        story["peers"] = [cite("team/other1")]
        with self.assertRaisesRegex(ValueError, "direct"):
            check_story(run, story)
        with self.assertRaisesRegex(ValueError, "run_id"):
            check_story(run, dict(story, run_id="wrong"))

    def test_a_pattern_requires_distinct_peers(self):
        run = self.scan()
        story = dict(draft(run), pattern="These two sets of readers keep a place.")
        story["peers"].append(cite("team/peer1"))
        with self.assertRaisesRegex(ValueError, "distinct peer"):
            check_story(run, story)
        story["peers"][1] = cite("team/peer2")
        self.assertIn(story["pattern"], build_report_html(self.root, ideas_path=self.write(story)).read_text())

    def test_demo_and_variety_are_required(self):
        run = self.scan()
        story = draft(run)
        first = story["ideas"][0]
        second = copy.deepcopy(first)
        story["ideas"].append(second)
        with self.assertRaisesRegex(ValueError, "unique"):
            check_story(run, story)
        second["id"] = "next"
        with self.assertRaisesRegex(ValueError, "different fields"):
            check_story(run, story)
        second["origins"] = [cite("team/other3")]
        check_story(run, story)
        first["demo"]["options"][0]["result"] = "Save for next time"
        with self.assertRaisesRegex(ValueError, "different results"):
            check_story(run, story)

    def test_supplied_page_is_labeled_and_never_requested(self):
        run = self.scan(pages=[PAGE])
        self.assertNotIn("example.org", str(self.calls))
        story = draft(run)
        story["ideas"][0]["origins"] = [dict(cite("page:radio"), quote=PAGE["text"], url="https://fake.org")]
        view = build_report_html(self.root, ideas_path=self.write(story)).read_text()
        self.assertIn("Supplied excerpt", view)
        self.assertIn(PAGE["url"], view)
        self.assertNotIn("fake.org", view)
        for link in ("javascript:alert(1)", "http://example.org", "https://a:b@site.org", "https://a.org/?token=x"):
            with self.assertRaises(ValueError):
                discover.supplied_pages([dict(PAGE, url=link)])

    def test_render_escape_theme_and_replay(self):
        first = self.scan()
        story = draft(first)
        story["headline"] = "</title><script>bad()</script>"
        initial = build_report_html(self.root, ideas_path=self.write(story)).read_text()
        self.assertNotIn("<script>", initial)
        self.assertNotIn("Secret", initial)
        self.assertIn('id="choice-1-1"', initial)
        self.assertNotIn('id="repo-theme"', initial)
        self.scan()
        self.assertNotIn("Pick it up", build_report_html(self.root).read_text())
        replay = build_report_html(self.root, run_id=first["run_id"]).read_text()
        self.assertEqual(replay, initial)
        (self.root / "manifest.json").write_text('{"theme_color":"#ac2277"}')
        view = build_report_html(self.root, theme="auto", run_id=first["run_id"]).read_text()
        self.assertIn('id="repo-theme" checked', view)
        self.assertIn("--accent:#ac2277", view)

    def test_repeat_requires_a_new_observation(self):
        first = self.scan()
        compile_story(self.root, first, self.write(draft(first)))
        second = self.scan()
        story = draft(second)
        with self.assertRaisesRegex(ValueError, "Already presented"):
            compile_story(self.root, second, self.write(story))
        self.assertIsNone(compile_story(self.root, second))
        story["ideas"][0]["origins"][0]["quote"] = "Revisit it on your next trip."
        compile_story(self.root, second, self.write(story))

    def test_invalid_and_mixed_report_modes(self):
        for params in ({"ideas_path": "file", "mode": "review"}, {"run_id": "../bad"},
                       {"legacy": True, "mode": "discover"}, {"mode": "discover"},
                       {"review_path": "file", "ideas_path": "file"}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                build_report_html(self.root, **params)

    def test_example_stays_in_sync_with_the_report_format(self):
        # The public report contains the short excerpts. Do not ship full third-party READMEs.
        example = json.loads((ROOT / "examples/ideas.zh.json").read_text())
        html = (ROOT / "examples/product-inspiration.html").read_text()
        products = {}
        for kind, refs in (("direct", example["peers"]), ("cross", example["ideas"][0]["origins"])):
            for ref in refs:
                key = ref["source"]
                products[key] = {"text": ref["quote"], "url": f"https://github.com/{key}#readme",
                                 "kind": kind, "area": key}
                self.assertIn(ref["quote"], html)
        check_story({"run_id": example["run_id"], "products": products}, example)
        self.assertIn(example["headline"], html)
        self.assertEqual(len(discover.plan(json.loads((ROOT / "examples/product.json").read_text()),
                                           breadth=2)), 4)


if __name__ == "__main__":
    unittest.main()
