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

    def test_meta_observer_feedback_is_explicit_and_aggregate_only(self):
        script = (ROOT / "web" / "omni-intelligence.js").read_text(encoding="utf-8")
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        service_worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("/v1/evolution/engine/observer-feedback", script)
        self.assertIn("/v1/evolution/engine/cycles", script)
        self.assertIn("Передать агрегированные сигналы", script)
        self.assertIn("nexus_session_id", script)
        self.assertIn("omni-intelligence.js?v=2", html)
        self.assertIn("omni-intelligence.css?v=2", html)
        self.assertIn("nexus-pwa-v177", service_worker)
        self.assertIn("omni-intelligence.js?v=2", service_worker)

    def test_ui_explains_verification_and_cost_limits(self):
        html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        script = (ROOT / "web" / "omni-intelligence.js").read_text(encoding="utf-8")
        self.assertIn('Совпадение мнений не является доказательством фактов', html)
        self.assertIn('Совпадение ответов не доказывает истинность', script)
        self.assertIn('могут тарифицироваться отдельно', html)


if __name__ == "__main__":
    unittest.main()
