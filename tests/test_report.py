import json
import re
import tempfile
import unittest
from pathlib import Path

from scripts.build_report import SKILL_ROOT, build_report_html, load_report_payload
from scripts.evidence import audit_report, web_url


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / ".alphadiff"
        self.data.mkdir()
        self.report = self.fixture("report_data.json")
        self.signals = self.fixture("latest_signals.json")

    @staticmethod
    def fixture(name):
        return json.loads((SKILL_ROOT / "examples" / name).read_text(encoding="utf-8"))

    def save(self, name, obj):
        (self.data / name).write_text(json.dumps(obj), encoding="utf-8")

    def test_demo_is_reproducible_and_isolated(self):
        self.save("report_data.json", {"private": "outside the demo"})
        path = build_report_html(self.root, demo=True, strict=True)
        self.assertEqual(path.read_text(encoding="utf-8"),
                         (SKILL_ROOT / "examples/sample-report.html").read_text(encoding="utf-8"))

    def test_preview_install_commands_match_download_branch(self):
        for name in ("README.md", "README.zh-CN.md"):
            guide = (SKILL_ROOT / name).read_text(encoding="utf-8")
            clones = re.findall(r"^git clone .*$", guide, flags=re.MULTILINE)
            preview = re.search(r"/archive/refs/heads/(.+?)\.zip", guide)
            self.assertTrue(clones, name)
            if preview:
                for command in clones:
                    self.assertIn(f"--branch {preview.group(1)} ", command, name)

    def test_edited_quote_blocks_output(self):
        self.report["voice_of_customer"][0]["quote"] += "!"
        self.save("latest_signals.json", self.signals)
        self.save("report_data.json", self.report)
        old = self.root / "alphadiff-report.html"
        old.write_text("last good brief", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"voice_of_customer\[0\].quote"):
            build_report_html(self.root, strict=True)
        self.assertEqual(old.read_text(encoding="utf-8"), "last good brief")

    def test_correct_quote_on_wrong_issue_fails(self):
        a, b = self.report["voice_of_customer"]
        a["url"] = b["url"]
        self.assertTrue(audit_report(self.report, self.signals))
        self.assertFalse(a["matched"])

    def test_comment_permalink(self):
        issue = self.signals["targets"][0]["issues"][0]
        comment = {"excerpt": "The export failed", "url": issue["url"] + "#issuecomment-2"}
        issue["top_comments"] = [comment]
        self.report["voice_of_customer"][0].update(url=comment["url"], quote="export failed")
        self.assertEqual(audit_report(self.report, self.signals), [])

    def test_strict_checks_experiment_and_missing_source(self):
        choice = self.report["decisions"][0]
        del choice["stop"]
        choice["url"] = "https://example.org/missing"
        errors = audit_report(self.report, self.signals)
        self.assertEqual(len(errors), 2)
        self.assertFalse(choice["matched"])

    def test_hold_does_not_invent_work(self):
        self.report["focus"] = {"decision_id": None, "revisit": "Two more users report this."}
        with self.assertRaisesRegex(ValueError, "hold"):
            audit_report(self.report, self.signals)
        self.report["decisions"].pop(0)
        self.assertEqual(audit_report(self.report, self.signals), [])

    def test_duplicate_and_dangling_ids(self):
        self.report["decisions"][1]["id"] = "handoff"
        with self.assertRaisesRegex(ValueError, "unique"):
            audit_report(self.report, self.signals)
        self.report["decisions"].clear()
        with self.assertRaisesRegex(ValueError, "focus"):
            audit_report(self.report, self.signals)

    def test_malformed_data_never_falls_back(self):
        self.save("latest_signals.json", self.signals)
        (self.data / "report_data.json").write_text("{")
        with self.assertRaisesRegex(ValueError, "report_data.json"):
            load_report_payload(self.root)

    def test_baseline_preserves_excerpts(self):
        self.save("latest_signals.json", self.signals)
        report = load_report_payload(self.root)
        self.assertTrue(report["voice_of_customer"][0]["matched"])
        self.assertEqual(report["decisions"], [])
        with self.assertRaisesRegex(ValueError, "Missing"):
            load_report_payload(self.root, strict=True)

    def test_script_boundary_and_snapshot_privacy(self):
        for url in ("javascript:alert(1)", "data:text/html,x", "https://secret@example.com"):
            self.assertFalse(web_url(url))
        self.signals["local_project"] = {"path": "/secret/test"}
        self.report["meta"]["project"] = "</script><script>test"
        self.save("latest_signals.json", self.signals)
        self.save("report_data.json", self.report)
        html = build_report_html(self.root, strict=True).read_text(encoding="utf-8")
        self.assertNotIn("</script><script>", html)
        self.assertNotIn("/secret/test", html)
