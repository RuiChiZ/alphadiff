"""End-to-end v0.7 boundary, history, evidence and tabular examples. Offline only."""
import contextlib
import copy
import io
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fieldwork
import link_issue
import novelty
from build_report import build_report_html


def example(name):
    return fieldwork.read(ROOT / "examples/fieldwork" / (name + ".json"))


class Fieldwork(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "product"
        self.root.mkdir()
        self.work = self.base / "public"
        self.plan = example("plan")
        self.draft = example("outside")
        self.link = example("connection")
        self.path = self.base / "connection.json"

    def collect(self):
        snapshot = fieldwork.collect(self.work, self.plan, self.fail)
        self.draft["run_id"] = snapshot["run_id"]
        return snapshot

    def seal(self):
        self.collect()
        packet = fieldwork.seal(self.work, self.draft, "en")
        self.link["fingerprint"] = packet["fingerprint"]
        return packet

    def publish(self, **kwargs):
        self.path.write_text(fieldwork.dump(self.link))
        return build_report_html(self.root, fieldwork_path=self.work, connection=self.path, **kwargs).read_text()

    def test_history_is_a_one_way_filter_and_debug_files_are_never_read(self):
        poison = "PRIVATE-ERROR-DO-NOT-USE"
        blocked = [self.root / s for s in ("README.md", "DEBUG.md", ".git/logs/HEAD",
                                          ".alphadiff/latest_signals.json", ".alphadiff/research/latest")]
        for f in blocked:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(poison)
        old = self.root / ".alphadiff/research/issues/old.json"
        old.parent.mkdir(parents=True)
        old.write_text(fieldwork.dump({"headline": poison, "lead": poison}))
        prior = self.base / "old.html"
        prior.write_text(f'<h1>{poison}</h1><script src="https://example.org"></script>')
        addresses, reads = [], []
        doc = self.plan["products"][0]["sources"][0]
        text = doc.pop("excerpt").encode()
        def fetch(url):
            addresses.append(url)
            return text, "text/plain"
        original = Path.open
        def track(path, *args, **kwargs):
            reads.append(path)
            self.assertNotIn(path, blocked)
            return original(path, *args, **kwargs)
        messages = io.StringIO()
        with patch.object(Path, "open", track), patch.object(link_issue, "detect_brand", self.fail), \
                contextlib.redirect_stdout(messages):
            self.draft["run_id"] = fieldwork.collect(self.work, self.plan, fetch)["run_id"]
            packet = fieldwork.seal(self.work, self.draft, "en")
            self.assertFalse(any(f.is_relative_to(self.root) for f in reads))
            self.link["fingerprint"] = packet["fingerprint"]
            public = (self.work / "outside.html").read_text()
            self.assertNotIn("Daybook", public)
            self.assertNotIn("#apply", public)
            linked = self.publish(priors=[prior])
            self.assertEqual(reads.count(old), 1)
            self.assertEqual(reads.count(prior), 1)
            self.assertIn("2 historical records", messages.getvalue())
            self.assertEqual(addresses, [doc["url"]])
            self.assertIn("Daybook", linked)
            self.assertIn("v0.7", linked)
            for chapter in re.findall(r"<article.*?</article>", public, re.S):
                self.assertIn(chapter, linked)
            self.assertEqual(public, (self.work / "outside.html").read_text())
            self.assertEqual(linked, build_report_html(self.root).read_text())
            self.assertEqual(linked, build_report_html(self.root, run_id=self.draft["run_id"]).read_text())
            self.assertEqual(reads.count(old), 1)
        self.assertNotIn(poison, linked + public + messages.getvalue())
        for file in list(self.work.iterdir()) + list(link_issue.folder(self.root).rglob("*.json")):
            self.assertNotIn(poison, file.read_text())

    def test_two_products_share_the_exact_public_reading(self):
        self.seal()
        before = (self.work / "sealed.json").read_bytes()
        first = self.publish()
        self.root = self.base / "second"
        self.root.mkdir()
        self.link["profile"].update(name="Inkpad", basis="A different fictional diary")
        self.link["application"]["title"] = "A different application"
        second = self.publish()
        self.assertNotIn("Daybook", second)
        self.assertIn("Inkpad", second)
        self.assertEqual(first[first.index("<article"):first.rindex('<div class="turn"')],
                         second[second.index("<article"):second.rindex('<div class="turn"')])
        self.assertEqual(before, (self.work / "sealed.json").read_bytes())
        with self.assertRaisesRegex(ValueError, "outside the public"):
            self.publish(output_name=self.work / "outside.html")

    def test_malformed_history_returns_no_content(self):
        self.seal()
        index = link_issue.folder(self.root) / "index/broken.json"
        index.parent.mkdir(parents=True)
        index.write_text('{"topics": [], "titles": ["PRIVATE"], "quotes": []}')
        with self.assertRaisesRegex(ValueError, "Cannot check") as error:
            self.publish()
        self.assertNotIn("PRIVATE", str(error.exception))
        self.assertFalse(link_issue.latest_id(self.root))

    def test_bad_plan_rejected_before_network(self):
        for target in (self.plan, self.plan["products"][0], self.plan["products"][0]["sources"][0]):
            target["context"] = "debug"
            with self.assertRaises(ValueError):
                self.collect()
            del target["context"]
        self.assertFalse(self.work.exists())

    def test_draft_requires_independent_fields_and_quoted_evidence(self):
        snap = self.collect()
        for obj in (self.draft, self.draft["cover"]["options"][0], self.draft["cases"][0]):
            obj["application"] = "private"
            with self.assertRaises(ValueError):
                fieldwork.seal(self.work, self.draft, "en")
            del obj["application"]
        for p in snap["products"].values():
            p["field"] = "Same industry"
        with self.assertRaisesRegex(ValueError, "fields"):
            fieldwork.validate(snap, self.draft)
        self.draft["cases"][0]["facts"][0]["evidence"][0]["quote"] = "fabricated quote here"
        with self.assertRaisesRegex(ValueError, "Quote not found"):
            fieldwork.seal(self.work, self.draft, "en")
        self.assertFalse((self.work / "sealed.json").exists())

    def test_reuse_edit_or_missing_seal_blocked(self):
        with self.assertRaises(OSError):
            self.publish()
        packet = self.seal()
        with self.assertRaisesRegex(ValueError, "fresh directory"):
            self.collect()
        with self.assertRaisesRegex(ValueError, "Already sealed"):
            fieldwork.seal(self.work, self.draft, "en")
        packet["draft"]["lead"] = "After the fact change"
        (self.work / "sealed.json").write_text(fieldwork.dump(packet))
        with self.assertRaisesRegex(ValueError, "has changed"):
            self.publish()
        self.assertFalse((self.root / "alphadiff-report.html").exists())

    def test_connection_cannot_append_debug_or_overwrite_story(self):
        self.seal()
        for section, key, wrong in (("profile", "log", "debug"), ("profile", "job", "TAPD-234"),
                                    ("application", "title", "Traceback (line"), ("application", "from", ["x","y"]),
                                    ("application", "from", ["obsidian"] * 2), ("application", "cases", [])):
            good = copy.deepcopy(self.link)
            self.link[section][key] = wrong
            with self.assertRaises(ValueError):
                self.publish()
            self.link = good
        self.link["fingerprint"] = "outdated"
        with self.assertRaisesRegex(ValueError, "exact sealed report"):
            self.publish()
        self.assertFalse(link_issue.latest_id(self.root))

    def test_name_in_external_prose_including_chinese(self):
        self.draft["lead"] = "这些工具能帮青鸟做什么？"
        self.seal()
        self.link["profile"]["name"] = "青鸟"
        with self.assertRaisesRegex(ValueError, "Project name"):
            self.publish()

    def test_theme_is_opt_in_and_replay_needs_no_original_folder(self):
        self.seal()
        (self.root / "manifest.json").write_text('{"theme_color":"#ac2277"}')
        self.assertNotIn('id="repo-theme"', self.publish())
        with self.assertRaisesRegex(ValueError, "published"):
            self.publish()
        self.work.rename(self.base / "moved")
        html = build_report_html(self.root, mode="fieldwork", theme="auto").read_text()
        self.assertIn("--accent:#ac2277", html)
        self.assertIn('id="repo-theme" type="checkbox" checked', html)

    def test_reject_invalid_modes_and_mixed_directories(self):
        self.seal()
        for params in ({"legacy": True}, {"mode": "research"}, {"issue_path": self.path},
                       {"run_id": self.draft["run_id"]}, {"priors": [self.base / "missing.html"]}):
            with self.assertRaises(ValueError):
                self.publish(**params)
        with self.assertRaisesRegex(ValueError, "outside"):
            build_report_html(self.base, fieldwork_path=self.work, connection=self.path)

    def test_hash_only_history_vetoes_topic_without_reopening_old_run(self):
        self.seal()
        self.publish()
        base = link_issue.folder(self.root)
        index = next((base / "index").glob("*.json")).read_text()
        self.assertNotIn(self.draft["topic"], index)
        self.assertNotIn("Daybook", index)
        next((base / "runs").glob("*.json")).write_text("invalid old archive")
        (self.root / "alphadiff-report.html").rename(self.base / "moved.html")
        self.work = self.base / "next"
        self.seal()
        with self.assertRaisesRegex(ValueError, "Repeated research topic"):
            self.publish()

    def test_legacy_deduplication_including_application_title_and_normalized_quotes(self):
        self.seal()
        prior = self.root / "alphadiff-report.html"
        prior.write_text("<h2>Find the first hint of a project!</h2>")
        with self.assertRaisesRegex(ValueError, "Repeated headline"):
            self.publish()
        refs = [ref for fact in self.draft["cases"][0]["facts"] for ref in fact["evidence"]]
        html = "".join(f'<blockquote>{r["quote"].upper()}<br>publisher</blockquote>' for r in refs)
        prior.write_text(html)
        with self.assertRaisesRegex(ValueError, "passages"):
            self.publish()
        self.assertEqual(prior.read_text(), html)
        old = self.root / ".alphadiff/discovery/stories/old.json"
        old.parent.mkdir(parents=True)
        old.write_text(fieldwork.dump({"ideas":[{"title":"Where did this idea start originally"}]}))
        with self.assertRaisesRegex(ValueError, "Repeated headline"):
            novelty.check(self.root, {"headline":"Where did this idea start originally?! Now"})

    def test_separate_sample_must_be_collected_later_and_quoted(self):
        self.seal()
        work = self.base / "test"
        snap = fieldwork.collect(work, self.plan, self.fail)
        demo = copy.deepcopy(self.link["application"]["demo"])
        refs = self.draft["cases"][0]["facts"][0]["evidence"]
        for option, ref in zip(demo["options"], refs):
            option["evidence"] = [ref]
        self.link["sample"] = dict(run_id=self.draft["run_id"], title="Small test", intro="An example",
                                   finding="Something changed", limit="Two cases only", demo=demo)
        with self.assertRaisesRegex(ValueError, "after sealing"):
            self.publish(sample_sources=self.work / "sources.json")
        self.link["sample"]["run_id"] = snap["run_id"]
        with self.assertRaises(ValueError):
            self.publish()
        demo["options"][0]["evidence"] = [{"source":"obsidian/links", "quote":"Made up example here"}]
        with self.assertRaisesRegex(ValueError, "Quote not found"):
            self.publish(sample_sources=work / "sources.json")
        demo["options"][0]["evidence"] = [refs[0]]
        html = self.publish(sample_sources=work / "sources.json")
        self.assertIn("Public records", html)
        self.assertIn("Small test", html)
        self.assertNotIn("Small test", (self.work / "outside.html").read_text())
        self.assertEqual(html, build_report_html(self.root).read_text())

    def tables(self):
        p = self.plan["products"][0]
        files = {"all": b'id,month,other\n1,Jan,"A,B"\n2,Jan,C\n3,Feb,D\n',
                 "actions": b'id,event\n1,opened\n1,opened\n2,other\n3,opened\n'}
        for name in files:
            p["sources"].append({"kind":"example", "id":name, "url":"https://example.org/" + name})
        snap = fieldwork.collect(self.work, self.plan, lambda url: (files[url.split("/")[-1]], "text/csv"))
        self.draft["run_id"] = snap["run_id"]
        self.draft["cover"] = {
            "prompt":"Which month?", "note":"Count unique IDs by month",
            "options":[{"label":"Count","outcome":"Equal"}, {"label":"Rate","outcome":"Unequal"}],
            "recount":{"universe":"obsidian/all", "events":"obsidian/actions", "format":"csv", "key":"id",
                       "category":"event", "period":"month", "periods":["Jan","Feb"], "match":"opened"}}
        return snap

    def test_recount_deduplicates_records_and_replays_offline(self):
        self.tables()
        packet = fieldwork.seal(self.work, self.draft, "zh")
        self.link["fingerprint"] = packet["fingerprint"]
        html = self.publish()
        self.assertIn("1 / 2</em>50.0%", html)
        self.assertIn("1 / 1</em>100.0%", html)
        self.assertIn("公开样本", html)
        self.assertEqual(html, build_report_html(self.root, mode="fieldwork").read_text())

    def test_recount_rejects_partial_ambiguous_or_unmatched_data(self):
        original = self.tables()
        for key, change in (("all", {"supplied":True}), ("actions", {"truncated":True}),
                            ("all", {"text":"id,month\n1,Jan\n1,Feb"}),
                            ("actions", {"text":"id,event\n100,opened"}),
                            ("all", {"text":"id,month,month\n1,Jan,Feb"})):
            snap = copy.deepcopy(original)
            snap["sources"]["obsidian/"+key].update(change)
            with self.assertRaises(ValueError):
                fieldwork.validate(snap, self.draft)
        for periods in (["Jan", "NoSuchMonth"], ["F","Feb"]):
            self.draft["cover"]["recount"]["periods"] = periods
            with self.assertRaises(ValueError):
                fieldwork.validate(original, self.draft)


if __name__ == "__main__":
    unittest.main()
