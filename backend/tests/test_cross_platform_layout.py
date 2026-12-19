import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class CrossPlatformLayoutTests(unittest.TestCase):
    def test_cross_platform_stylesheet_is_loaded_and_precached(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        css = (ROOT / "web" / "cross-platform.css").read_text(encoding="utf-8")
        self.assertIn('cross-platform.css?v=1', page)
        self.assertIn("'./cross-platform.css?v=1'", worker)
        self.assertIn("nexus-pwa-v232", worker)
        self.assertIn("@media(min-width:900px)", css)
        self.assertIn("@media(min-width:1440px)", css)
        self.assertIn("@media(max-width:600px)", css)

    def test_accessibility_and_input_safety_rules_are_present(self):
        css = (ROOT / "web" / "cross-platform.css").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", css)
        self.assertIn("prefers-reduced-motion:reduce", css)
        self.assertIn("forced-colors:active", css)
        self.assertIn("env(safe-area-inset-bottom)", css)
        self.assertIn("touch-action:manipulation", css)
        self.assertIn("overflow-wrap:anywhere", css)


if __name__ == "__main__":
    unittest.main()
