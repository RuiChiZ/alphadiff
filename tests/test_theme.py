"""The report follows the target project, including on machines without the skill's assets."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_report import build_report_html
from history import persist
from report_theme import detect_brand, luminance, normalize, readable


class ReportTheme(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        persist(self.project, {
            "schema_version": "0.4", "run_id": "20260101T000000000000Z",
            "previous_run": None, "fetched_at": "2026-01-01T00:00:00Z",
            "project": "external", "sources": {"github:org/demo": {"status": "ok"}},
            "summary": dict(baseline=0, new=0, changed=0, unchanged=0, skipped=0, failed=0),
            "targets": [],
        })

    def write(self, path, text):
        path = self.project / path
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")

    def test_default_and_auto(self):
        self.write("public/manifest.json", '{"theme_color":"#c07"}')
        default = build_report_html(self.project).read_text()
        self.assertIn('data-initial-theme="optiver"', default)
        self.assertIn('id="repo-theme" type="checkbox">', default)
        self.assertEqual(default, build_report_html(self.project, theme="optiver").read_text())
        auto = build_report_html(self.project, theme="auto").read_text()
        self.assertIn('data-initial-theme="repo"', auto)
        self.assertIn('id="repo-theme" type="checkbox" checked>', auto)
        self.assertIn('--brand:#cc0077;', auto)

    def test_no_brand_in_target_falls_back_even_when_skill_has_its_own_banner(self):
        self.write("manifest.json", "{malformed")
        self.write("index.html", '<meta name="theme-color" content="#fff">')
        self.write("main.css", "--primary:var(--dynamic);")
        self.write("assets/logo.svg", '<svg fill="#333333"></svg>')
        default = build_report_html(self.project).read_text()
        self.assertEqual(default, build_report_html(self.project, theme="auto").read_text())
        self.assertNotIn('id="repo-theme"', default)

    def test_precedence_and_common_formats(self):
        self.write("assets/banner.svg", '<svg><path fill="#34D399"/><path stroke="#fff"/></svg>')
        self.assertEqual("#34d399", detect_brand(self.project).color)
        self.write("src/app/globals.css", "/*--brand:#f80;*/ :root { --color-primary: rgb(120, 50, 230); }")
        self.assertEqual("#7832e6", detect_brand(self.project).color)
        self.write("index.html", '<meta content="#f80" name="theme-color">')
        self.assertEqual("#ff8800", detect_brand(self.project).color)
        self.write("manifest.webmanifest", '{"theme_color":"#0088cc"}')
        self.assertEqual("#0088cc", detect_brand(self.project).color)

    def test_unsafe_and_unsupported_values(self):
        for s in ("#12345", "rgb(256,1,1)", "#123abc;}body{display:none", "red", None):
            self.assertIsNone(normalize(s))
        with tempfile.TemporaryDirectory() as outside:
            other = Path(outside) / "external.css"
            other.write_text(":root{--primary:#f80;}")
            (self.project / "style.css").symlink_to(other)
            self.assertIsNone(detect_brand(self.project))

    def test_dark_accents_adjust_for_contrast(self):
        for accent in ("#170050", "#ffcc00", "#34d399", "#0066ff", "#ed2b10"):
            color = readable(accent, "#26334b")
            self.assertGreaterEqual((luminance(color) + .05) / (luminance("#26334b") + .05), 4.5)
