import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class OmniFrontendContractTests(unittest.TestCase):
    def test_panel_is_wired_to_real_api_module(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "omni-intelligence.js").read_text(encoding="utf-8")
        self.assertIn('id="openOmniIntelligence"', html)
        self.assertIn('id="versalOmniPanel"', html)
        self.assertIn('/v1/omni-intelligence/status', script)
        self.assertIn('/v1/omni-intelligence/run', script)
        self.assertIn('Authorization:', script)

    def test_ui_explains_verification_and_cost_limits(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "omni-intelligence.js").read_text(encoding="utf-8")
        self.assertIn('Совпадение мнений не является доказательством фактов', html)
        self.assertIn('Совпадение ответов не доказывает истинность', script)
        self.assertIn('могут тарифицироваться отдельно', html)


if __name__ == "__main__":
    unittest.main()
