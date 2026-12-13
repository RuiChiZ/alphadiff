import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from scripts.build_report import build_report_html, load_report_payload
from scripts.decision_memory import (
    add_decision, list_decisions, render_memory, report_drafts, review_decision,
)
from scripts.memory import adopt


class FixTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "Notes"
        self.data = self.root / ".alphadiff"
        self.data.mkdir(parents=True)
        self.readme = self.root / "README.md"
        self.anchor = "python obsolete_entry.py"
        self.readme.write_text(f"Try Notes\n  {self.anchor}\npython wrong_test.py\n")
        self.issue = {
            "id": "start", "verdict": "Fix", "title": {"en": "Fix startup", "zh": "修正启动命令"},
            "our_gap": "The documented command exits 2.", "reproduce": "Follow the Quickstart.",
            "plan": "Point the example at main.py.", "success": "Prints Ready and exits 0.",
            "local_path": "README.md", "local_anchor": self.anchor,
        }
        self.report = {
            "meta": {"project": "Notes", "title": "Can a newcomer start?"},
            "executive_verdict": {"headline": "Repair the quickstart."},
            "focus": {"decision_id": "start"}, "decisions": [self.issue],
        }
        self.save()

    def save(self):
        (self.data / "report_data.json").write_text(json.dumps(self.report))

    def test_multiple_fixes_need_no_watchlist_or_competitor(self):
        self.report["decisions"].insert(0, dict(self.issue, id="tests", title="Tests",
                                                local_anchor="python wrong_test.py"))
        self.save()
        report = load_report_payload(self.root, strict=True)
        self.assertEqual(report["audit"], {"checked": 2, "matched": 2})
        self.assertEqual([d["local_line"] for d in report["decisions"]], [3, 2])
        self.assertNotIn(self.anchor, build_report_html(self.root, strict=True).read_text(encoding="utf-8"))
        self.assertEqual(list(report_drafts(self.root)), ["start", "tests"])
        self.assertIn("L3", adopt(self.root, "tests", None, "en")["source"])

    def test_only_checked_lines_get_locations(self):
        self.issue["local_line"] = 1
        self.save()
        self.assertEqual(load_report_payload(self.root, strict=True)["decisions"][0]["local_line"], 2)
        html = build_report_html(self.root, strict=True)
        original = html.read_bytes()
        for text in ("", self.anchor + "\n" + self.anchor, self.anchor + "\n\0"):
            self.readme.write_text(text)
            with self.assertRaisesRegex(ValueError, "unique line"):
                build_report_html(self.root, strict=True)
            self.assertEqual(html.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "unique line"):
            adopt(self.root, "start", None, "en")

    def test_no_ambiguous_or_out_of_project_paths(self):
        outside = self.root.parent / "outside.txt"
        outside.write_text(self.anchor)
        (self.data / "notes").write_text(self.anchor)
        for path in (str(self.readme), "../outside.txt", ".alphadiff/notes", ".", "missing", "README.md\0"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "local_anchor"):
                self.issue["local_path"] = path
                self.save()
                load_report_payload(self.root, strict=True)
        try:
            (self.root / "link").symlink_to(outside)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.issue["local_path"] = "link"
        self.save()
        with self.assertRaisesRegex(ValueError, "local_anchor"):
            load_report_payload(self.root, strict=True)

    def test_local_fixes_need_reproduction_and_acceptance(self):
        for changes in ({"reproduce": " "}, {"success": None}, {"local_anchor": ["ambiguous"]},
                        {"url": "https://example.org"}, {"competitor_move": "A new feature"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.report["decisions"] = [dict(self.issue, **changes)]
                self.save()
                load_report_payload(self.root, strict=True)

    def test_fix_cannot_be_hidden_under_hold_or_trial(self):
        for focus in (None, {"decision_id": None, "revisit": "Later"}, {"decision_id": "unknown"}):
            if focus:
                self.report["focus"] = focus
            else:
                self.report.pop("focus")
            self.save()
            with self.assertRaisesRegex(ValueError, "Fix"):
                load_report_payload(self.root, strict=True)
        self.report["focus"] = {"decision_id": "start"}
        self.report["decisions"].append(dict(self.issue, id="trial", verdict="Copy"))
        self.save()
        with self.assertRaisesRegex(ValueError, "Fix"):
            load_report_payload(self.root, strict=True)

    def test_prefill_is_private_optional_and_checked_again_on_save(self):
        html = render_memory(self.root, live=True)
        self.assertIn("Fix startup", html)
        self.assertNotIn(self.anchor, html)
        self.assertNotIn("Fix startup", render_memory(self.root))
        self.assertEqual(list_decisions(self.root), [])
        draft = report_drafts(self.root)["start"]["zh"]
        self.issue["plan"] = "Replace example"
        self.save()
        with self.assertRaisesRegex(ValueError, "changed"):
            add_decision(self.root, dict(draft, draft=draft))
        self.assertEqual(list_decisions(self.root), [])
        self.readme.write_text("Updated instructions")
        self.assertIn('"stale": true', render_memory(self.root, live=True))

    def test_same_day_fix_retains_original_evidence_after_repair(self):
        result = adopt(self.root, "start", None, "zh")
        self.assertTrue(result["due"])
        self.assertEqual(result["review_on"], dt.date.today().isoformat())
        self.assertEqual(result["question"], "修正启动命令")
        self.assertIn("README.md · L2", result["source"])
        self.assertIn(self.issue["reproduce"], result["why"])
        self.assertIn('"drafts": []', render_memory(self.root, live=True))
        self.readme.write_text("python main.py")
        review_decision(self.root, result["id"], {"status": "complete", "outcome": "Exit 2 → 0"})
        self.assertEqual(list_decisions(self.root, due_only=True), [])
        self.assertIn("Exit 2 → 0", render_memory(self.root, live=True))

    def test_hold_does_not_prefill_a_new_decision(self):
        self.report.update(focus={"decision_id": None, "revisit": "Check for reports"}, decisions=[])
        self.save()
        self.assertEqual(report_drafts(self.root), {})
        with self.assertRaisesRegex(ValueError, "focus"):
            adopt(self.root, "start", None, "zh")
