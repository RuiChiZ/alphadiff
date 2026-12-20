"""Offline acceptance checks for the human-in-the-loop workflow."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hitl
import render_hitl
from fieldwork import read, dump


class Reviews(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.base = self.root / ".alphadiff" / "hitl"
        self.state = hitl.initial()
        self.file = self.root / "overview.md"
        self.file.write_text("Overview\nSelect a secret clip\nand mark it here")
        self.top = dict(headline="A new cut", summary="Work across cuts", question="Who delivers?")
        self.product = dict(**self.top, name="PrivateStudio", audience="Editors", scope="Current workspace",
                            facts=[dict(id="fact", label="Home", text="Mark clips",
                                        quote="secret clip and mark")],
                            flows=[], paths=[], positions=[])
        self.queries = {"queries":[]}
        self.directions = dict(**self.top, directions=[])
        self.plan = {"products":[]}
        for key in ("cut","play"):
            self.product["flows"].append(dict(
                id=key, title=key, who="Client", trigger="Received footage", problem="Locate change",
                outcome="Ready for review", reuse="Notes", unknown="Cost",
                steps=[dict(label=k, detail="Review the timestamp", kind=k, refs=["fact"])
                       for k in ("available","manual")]))
            self.queries["queries"].append(dict(area=key,query="video "+key))
            self.directions["directions"].append(dict(
                id=key, title="Review", flow=key, why="Interesting", unknown="Collaboration",
                projects=[dict(repo="pub/"+key, role="peer", reason="Review clips")]))
            self.plan["products"].append(dict(id=key, name="Public", role="peer", repo="pub/"+key,
                capability=key, field="Film", why="Comment on frames", sources=[
                    dict(id="guide", path="README.md", title="Read", kind="readme"),
                    dict(id="code", path="player.py", lines="L2", title="Save", kind="implementation")]))
        self.product["paths"].append(dict(title="Screen",
            nodes=[dict(flow=k, label=k) for k in ("cut","play")]))
        self.product["positions"].append(dict(id="lens",title="Approval tool",reason="Labeled clips",
                                             counter="No final cut",signal="Who comments?",flows=["cut"]))
        self.study = dict(**self.top, scope="Static", cases=[dict(
            product="cut", title="Frame markers", workflow="Highlight and return", overlap="Review",
            insight="Index the frame", limit="Manual", facts=[
                dict(text=q, evidence=[dict(source="cut/"+kind,quote=q)])
                for kind,q in (("guide","Add markers by frame"),("code","save_frame(timestamp)"))])])
        self.options = dict(**self.top,topic="Notes over time",opportunities=[{
            "id":"jump","title":"Keep an anchor", "from":["cut"],"capability":"cut",
            "existing":"Text notes","change":"Save the frame","why":"Recall","against":"Cost",
            "test":"Open two cuts","stop":"Links drift"}])
        self.api = Mock(side_effect=self.forge)
        self.fetch = Mock(side_effect=lambda url: (
            b"Frame markers\nAdd markers by frame to review the clip." if url.endswith("md")
            else b"def change(timestamp):\n    save_frame(timestamp)","text/plain"))

    def forge(self, path):
        def project(key):
            return dict(full_name="pub/"+key, private=False, license={"spdx_id":"MIT"})
        if path.startswith("search/"):
            return {"items":[project("cut"),project("play")]}
        if path.endswith("commits/HEAD"):
            return {"sha":"f"*40}
        return project(path.split("/")[-1])

    def step(self, name, data=None, **kw):
        hitl.advance(self.state, name, self.root, data, api=self.api, fetch=self.fetch, **kw)

    def draft(self):
        self.step("product", self.product, overview=self.file)

    def respond(self, action="approve", **kw):
        self.step("respond", dict(revision=self.state["pending"]["revision"], action=action, **kw))

    def map(self):
        self.draft()
        self.respond(marks={"cut":"primary"})
        self.step("search", self.queries)
        self.step("map", self.directions)

    def investigate(self):
        self.map()
        self.respond(marks={"play":"skip"})
        self.plan["products"].pop()
        self.step("collect", self.plan)
        self.step("study", self.study)

    def test_stop_before_all_network_and_history(self):
        with patch.object(hitl.novelty, "check", side_effect=AssertionError):
            self.draft()
            for action in ("search","map","collect","study","options","product","restart"):
                with self.assertRaises(ValueError):
                    self.step(action,self.queries)
        self.api.assert_not_called()
        self.fetch.assert_not_called()
        self.assertIsNone(self.state["memory"])
        html = render_hitl.render(self.state)
        self.assertIn('L2–3',html)
        self.assertIn('未直接核对源码',html)
        self.assertNotIn("secret clip",html+str(self.state))
        self.assertNotIn(str(self.file),html+str(self.state))

    def test_repository_input_and_bad_evidence(self):
        fact = self.product["facts"][0]
        for path in ("../overview.md","debug.log","missing.md"):
            fact["path"] = path
            with self.assertRaises(ValueError):
                self.step("product",self.product)
        fact["path"] = "overview.md"
        self.step("product", self.product, lang="en")
        self.assertIn('1 project files checked',render_hitl.render(self.state))

    def test_revision_bound_to_current_review_and_cycle(self):
        self.draft()
        original = self.state["pending"]["revision"]
        for kw in (dict(action=""), dict(action="yes"), dict(marks={"other":"skip"}),
                   dict(marks={"cut":"correct"}), dict(marks={"play":"skip","cut":"skip"})):
            with self.assertRaises(ValueError):
                self.respond(**kw)
        self.respond("revise", notes={"cut":"Used by designers"})
        self.assertEqual(self.state["stage"],"product")
        self.assertIsNone(self.state["memory"])
        self.product["corrections"] = ["Designers use clips"]
        self.draft()
        with self.assertRaises(ValueError):
            self.step("respond",dict(revision=original,action="approve"))
        self.respond(marks={"lens":"open"},comment="current discussion")
        memory = self.state["memory"]
        self.assertIn("Designers use clips",str(memory))
        self.assertNotIn("current discussion",str(memory))
        self.assertNotIn("Approval tool",str(memory))
        with self.assertRaises(ValueError):
            self.step("respond",dict(revision=original,action="approve"))

    def test_invalid_refs_context_or_injected_html(self):
        for key in ("paths","facts","positions"):
            changed = dict(self.product)
            changed[key] = []
            with self.assertRaises(ValueError):
                self.step("product", changed, overview=self.file)
        self.product["flows"][0]["steps"][0]["refs"] = ["missing"]
        with self.assertRaises(ValueError):
            self.draft()
        self.product["flows"][0]["steps"][0]["refs"] = ["fact"]
        self.product["headline"] = "<script>alert(1)</script>"
        self.draft()
        self.assertIn("&lt;script&gt;", render_hitl.render(self.state))

    def test_approved_scope_only_before_calls(self):
        self.map()
        self.assertIn("pub/cut",render_hitl.render(self.state))
        self.assertNotIn("PrivateStudio",str(self.api.mock_calls))
        self.api.reset_mock()
        with self.assertRaises(ValueError):
            self.step("collect", self.plan)
        self.respond(marks={"play":"skip"})
        with self.assertRaises(ValueError):
            self.step("collect",self.plan)
        self.api.assert_not_called()
        self.fetch.assert_not_called()

    def test_reject_product_scope_before_search(self):
        self.draft()
        self.respond(marks={"cut":"skip"})
        with self.assertRaises(ValueError):
            self.step("search",self.queries)
        self.api.assert_not_called()

    def test_study_proofs_and_no_unreviewed_opportunity(self):
        self.investigate()
        self.assertIn('/blob/'+'f'*40+'/player.py#L2',render_hitl.render(self.state))
        with self.assertRaises(ValueError):
            self.step("options",self.options)
        self.respond("revise", marks={"cut":"deepen"})
        bad = copy.deepcopy(self.study)
        bad["cases"][0]["facts"][1]["evidence"][0]["quote"]="def change(timestamp):"
        with self.assertRaises(ValueError):
            self.step("study",bad)
        self.step("study",self.study)
        self.respond(marks={"cut":"skip"})
        with self.assertRaises(ValueError):
            self.step("options",self.options)
        self.step("options",dict(self.options,opportunities=[],no_go="Insufficient evidence"))
        self.assertIn("Insufficient evidence",render_hitl.render(self.state))

    def test_persist_resume_and_novelty(self):
        self.investigate()
        self.respond()
        self.step("options",self.options)
        self.assertIn("Keep an anchor",render_hitl.render(self.state))
        self.respond(marks={"jump":"save"})
        self.assertEqual(self.state["stage"],"complete")
        hitl.persist(self.base,self.state)
        self.state = hitl.load(self.base)
        self.assertEqual("save",self.state["reviews"]["options"]["marks"]["jump"])
        with self.assertRaisesRegex(ValueError,"Repeated"):
            hitl.novelty.check(self.root,self.options)
        self.step("restart")
        self.assertIn("primary",str(self.state["memory"]))
        self.assertNotIn("pub/cut",str(self.state))
        self.draft()
        self.assertIn("与上次确认版对照",render_hitl.render(self.state))

    def test_deepen_returns_to_study_and_requires_another_approval(self):
        self.investigate()
        self.respond()
        self.step("options",self.options)
        self.respond("revise",marks={"jump":"deepen"})
        self.assertEqual(self.state["stage"],"study")
        with self.assertRaises(ValueError):
            self.step("options",self.options)
        self.step("study",self.study)
        self.assertIsNotNone(self.state["pending"])

    def test_corrupt_state_fails_closed(self):
        self.draft()
        hitl.persist(self.base,self.state)
        self.assertEqual(hitl.load(self.base),self.state)
        file = self.base/"session.json"
        file.write_text(dump(dict(read(file),stage="map")))
        with self.assertRaises(ValueError):
            hitl.load(self.base)

    def test_commercial_supplement_limited_to_approved_site(self):
        direction = self.directions["directions"][0]
        direction["projects"].append(dict(name="Studio", website="https://example.org/",
                                           role="peer", reason="Commercial workflow"))
        self.map()
        self.assertIn("https://example.org/", render_hitl.render(self.state))
        self.respond()
        self.api.reset_mock()
        row = dict(id="vendor", commercial=True, name="Studio", website="https://example.org/",
                   role="peer", field="Video", capability="cut", why="Review cuts",
                   sources=[dict(id="copy", kind="help", title="Guide", url="https://unrelated.org/help.md")])
        self.plan["products"].append(row)
        with self.assertRaises(ValueError):
            self.step("collect", self.plan)
        self.api.assert_not_called()
        self.fetch.assert_not_called()
        row["sources"][0]["url"] = "https://example.org/help.md"
        self.step("collect", self.plan)
        extra = copy.deepcopy(self.study["cases"][0])
        extra["product"] = "vendor"
        extra["facts"] = [dict(text=q, evidence=[dict(source="vendor/copy",quote=q)])
                          for q in ("Frame markers","Add markers by frame")]
        self.study["cases"].append(extra)
        self.step("study", self.study)
        self.assertIn("https://example.org/help.md",render_hitl.render(self.state))
