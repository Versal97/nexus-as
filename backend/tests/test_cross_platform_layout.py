import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class CrossPlatformLayoutTests(unittest.TestCase):
    def test_responsive_layer_is_loaded_through_existing_app_and_cache_is_bumped(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn('app.js?v=168', page)
        self.assertIn("nexus-pwa-v240", worker)
        self.assertIn("const appAsset='./app.js?v=168';", worker)
        self.assertIn("@media(min-width:900px)", app)
        self.assertIn("@media(min-width:1440px)", app)
        self.assertIn("@media(max-width:600px)", app)

    def test_accessibility_and_input_safety_rules_are_present(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn(":focus-visible", app)
        self.assertIn("prefers-reduced-motion:reduce", app)
        self.assertIn("forced-colors:active", app)
        self.assertIn("env(safe-area-inset-bottom)", app)
        self.assertIn("touch-action:manipulation", app)
        self.assertIn("overflow-wrap:anywhere", app)
        self.assertIn("if(data.meta_observer)", app)
        self.assertIn("собственный текст ответа прочитан", app)
        self.assertIn("Факты и источники этим проходом не подтверждаются", app)
        self.assertIn("async function runChatQualityReview", app)
        self.assertIn("/v1/meta-observer/audit", app)


if __name__ == "__main__":
    unittest.main()
