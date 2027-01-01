import unittest
from pathlib import Path


class ChatSpeedDefaultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_source = (Path(__file__).resolve().parents[1] / ".." / "web" / "app.js").resolve().read_text(encoding="utf-8")

    def test_new_browser_profiles_use_standard_reasoning(self):
        self.assertIn("reasoningSelect.value=storageGet(reasoningKey)||'medium';", self.app_source)

    def test_legacy_implicit_xhigh_default_is_migrated(self):
        self.assertIn("savedReasoning==='xhigh'?'medium'", self.app_source)

    def test_deep_reasoning_remains_available(self):
        index_source = (Path(__file__).resolve().parents[1] / ".." / "web" / "index.html").resolve().read_text(encoding="utf-8")
        self.assertIn('value="xhigh"', index_source)


if __name__ == "__main__":
    unittest.main()
