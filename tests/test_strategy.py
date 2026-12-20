"""Product evidence, GitHub search, attribution and publication with an offline fake forge."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import brief
import fieldwork
import github_first
import novelty
import product_context
import strategy
from build_report import build_report_html


class Strategy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.project = base / "project"
        self.project.mkdir()
        self.work = base / "research"
        self.draft = base / "draft.json"
        self.out = self.project / "alphadiff-report.html"
        self.queries = {"queries": []}
        self.plan = {"products": []}
        self.profile = dict(name="PrivateCut", audience="Editors", purpose="Review a cut",
                            unknowns="Guest access", basis="Navigation", areas=[])
        self.story = dict(topic="Comment timing", headline="What changed between cuts?",
                          lead="The same frame needs a stable reference.", scope="Two tools", cases=[],
                          opportunities=[{"title":"Anchor a comment", "capability":"Player",
                                          "from":["one"], "change":"Link the timestamp",
                                          "test":"Review a cut", "stop":"No one opens the scene"}])
        self.calls = []
        for pid, role, area in (("one", "peer", "Player"), ("two", "adjacent", "Export")):
            path = area + "Menu.ts"
            quote = "Open local-only " + area
            (self.project / path).write_text(quote)
            self.profile["areas"].append(dict(name=area, path=path, quote=quote, task="Use " + area))
            self.queries["queries"].append(dict(area=area, query="video " + area))
            self.plan["products"].append(dict(
                id=pid, name=pid, field="Video", role=role, repo="studio/" + pid,
                why="Locate the frame", capability=area, sources=[
                    dict(id="guide", kind="readme", title="Help", path="README.md"),
                    dict(id="code", kind="implementation", title="Code", path="src/player.py", lines="L2")]))
            facts = [dict(text=text, evidence=[dict(source=pid + "/" + kind, quote=text)])
                     for kind, text in (("guide", "Annotate the frame"), ("code", "save_frame(timecode)"))]
            self.story["cases"].append(dict(product=pid, title="How to " + area, facts=facts,
                                            insight="Preserve the timestamp", limit="Manual action"))

    def api(self, path):
        self.calls.append(path)
        def repo(pid):
            return dict(full_name="studio/" + pid, private=False, license={"spdx_id":"MIT"})
        if path.startswith("search/repositories?"):
            return {"items":[repo("one"), repo("two"), dict(repo("old"), archived=True),
                             dict(repo("closed"), private=True), dict(repo("unknown"), license=None)]}
        if path.endswith("/commits/HEAD"):
            return {"sha":"a" * 40}
        return repo(path.split("/")[-1])

    def fetch(self, url):
        self.calls.append(url)
        if url.endswith(".md"):
            return b"Annotate the frame and share with guests.", "text/plain"
        return b"def create_marker(timecode):\n    save_frame(timecode)\n", "text/plain"

    def run_research(self, mode="repository"):
        data = copy.deepcopy(self.profile)
        root = overview = None
        if mode == "repository":
            root = self.project
        else:
            if mode == "overview":
                overview = self.work.parent / "overview.md"
                overview.write_text("\n".join(a["quote"] for a in data["areas"]))
                data["basis"] = "Supplied notes"
            for area in data["areas"]:
                area.pop("path")
                if mode == "partial":
                    area.pop("quote")
        strategy.start(self.work, data, root, overview)
        found = strategy.search(self.work, self.queries, self.api)
        self.assertEqual(set(found["candidates"]), {"studio/one", "studio/two"})
        run = strategy.collect(self.work, self.plan, self.fetch, self.api)
        self.story["run_id"] = run["run_id"]
        self.draft.write_text(json.dumps(self.story))
        return run

    def publish(self):
        build_report_html(self.project, strategy_path=self.work, brief_path=self.draft, lang="zh")
        return self.out.read_text()

    def test_end_to_end_replay_and_privacy(self):
        run = self.run_research()
        self.assertEqual(run["profile"]["verified_files"], 2)
        self.assertNotIn("PrivateCut", str(self.calls))
        for value in ("local-only", "PlayerMenu.ts"):
            self.assertNotIn(value, str(self.calls) + str(run))
        with patch.object(brief, "detect_brand", side_effect=AssertionError):
            page = self.publish()
        self.assertIn("/blob/" + "a" * 40 + "/src/player.py#L2", page)
        self.assertIn("已核对 2 份项目文件", page)
        with patch.object(github_first, "api", side_effect=AssertionError):
            self.assertEqual(page, build_report_html(self.project).read_text())
        with self.assertRaises(ValueError):
            self.publish()
        with self.assertRaisesRegex(ValueError, "Repeated"):
            novelty.check(self.project, self.story)
        with self.assertRaises(ValueError):
            build_report_html(self.project, ".alphadiff/strategy/latest", mode="strategy")

    def test_markdown_basis(self):
        run = self.run_research("overview")
        self.assertNotIn("local-only", str(run))
        self.assertIn("依据产品说明 · 未直接核对仓库", self.publish())

    def test_partial_label(self):
        self.run_research("partial")
        self.assertIn("未接入目标仓库", self.publish())

    def test_mismatched_or_debug_context(self):
        (self.project / "debug-menu.ts").write_text("Open local-only Player")
        (self.project / "Nav.ts").symlink_to(self.project / "debug-menu.ts")
        self.assertEqual(set(product_context.surfaces(self.project)), {"PlayerMenu.ts","ExportMenu.ts"})
        for path in ("debug-menu.ts", "Nav.ts", "../Nav.ts", "ExportMenu.ts", ".alphadiff/index.md"):
            self.profile["areas"][0]["path"] = path
            with self.assertRaises(ValueError):
                product_context.profile(self.profile, self.project)
        self.profile["purpose"] = "DEBUG: earlier task"
        with self.assertRaisesRegex(ValueError, "debugging"):
            product_context.profile(self.profile, self.project)

    def test_unsafe_query_rejected_before_requests(self):
        for value in ("PrivateCut", "repo:studio/one", "https://example.org", "BUG-123",
                      "owner@example.org", "/workspace/private"):
            self.queries["queries"][-1]["query"] = value
            with self.assertRaises(ValueError):
                github_first.search(product_context.profile(self.profile, self.project), self.queries, self.api)
        self.assertFalse(self.calls)

    def test_breadth_and_open_source_first(self):
        profile = product_context.profile(self.profile, self.project)
        with self.assertRaisesRegex(ValueError, "across product"):
            github_first.search(profile, {"queries":self.queries["queries"][:1]}, self.api)
        first, second = self.plan["products"]
        for products in ([second, first], [first, first], [first, dict(second, role="cross")],
                         [first, dict(second, capability="Player")], [first, dict(second, repo=None)]):
            with self.assertRaises(ValueError):
                strategy.check_mix(products, profile)

    def test_document_cannot_substitute_for_implementation(self):
        first = self.plan["products"][0]
        for path in ("README.md", "docs/fake.py", "tests/fake.js", "../escape.py"):
            first["sources"][-1]["path"] = path
            with self.assertRaises(ValueError):
                github_first.documents(first, {"studio/one"}, self.api)

    def test_reject_wrong_source_line_and_unsupported_claim(self):
        run = self.run_research()
        case = self.story["cases"][0]
        for source, quote in (("one/code", "def create_marker(timecode):"), ("one/code", "something made up"),
                              ("two/code", "save_frame(timecode)"), ("one/guide", "Annotate the frame")):
            case["facts"][1]["evidence"] = [dict(source=source, quote=quote)]
            with self.assertRaises(ValueError):
                brief.validate(run, self.story)

    def test_idea_needs_peer_and_covered_area(self):
        run = self.run_research()
        idea = self.story["opportunities"][0]
        for sources, area in ((["two"], "Export"), (["one"], "Export"), (["one"], "unknown")):
            idea.update({"from":sources, "capability":area})
            with self.assertRaises(ValueError):
                brief.validate(run, self.story)

    def test_escape_partial_coverage_and_tampering(self):
        self.story.update(headline="<script>alert(1)</script>")
        run = self.run_research()
        page = self.publish()
        self.assertIn("&lt;script&gt;", page)
        run["profile"]["areas"]["Unknown"] = "Several ideas"
        with self.assertRaises(ValueError):
            strategy.verify(run)
        path = brief.folder(self.project) / "runs" / (run["run_id"] + ".json")
        archive = fieldwork.read(path)
        archive["brief"]["lead"] = "Other text"
        path.write_text(json.dumps(archive))
        with self.assertRaises(ValueError):
            build_report_html(self.project, mode="strategy")


if __name__ == "__main__":
    unittest.main()
