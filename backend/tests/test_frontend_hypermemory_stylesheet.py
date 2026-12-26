from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class HyperMemoryStylesheetContractTests(unittest.TestCase):
    def test_hypermemory_uses_existing_stylesheet_without_missing_request(self):
        index = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        learning_css = (ROOT / "web" / "self-learning.css").read_text(encoding="utf-8")

        self.assertNotIn('href="hypermemory.css', index)
        self.assertIn(".hypermemory-panel{", learning_css)
        self.assertIn(".hypermemory-search{", learning_css)


if __name__ == "__main__":
    unittest.main()
