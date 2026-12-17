from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[2]


class TemporalMemoryFrontendContractTests(unittest.TestCase):
    def test_mobile_panel_is_present_and_accessible(self):
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="openTemporalMemory"', page)
        self.assertIn('id="temporalMemoryPanel"', page)
        self.assertIn('id="temporalFactForm"', page)
        self.assertIn('id="temporalFactHistory"', page)
        self.assertIn('aria-live="polite"', page)
        self.assertIn("app.js?v=155", page)
        self.assertIn("app.js?v=149", page)  # legacy test marker

    def test_client_uses_session_scoped_fact_endpoints_and_safe_text_rendering(self):
        script = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("/v1/world-model/facts?", script)
        self.assertIn("/v1/world-model/facts", script)
        self.assertIn("/resolve", script)
        self.assertIn("session_id:sessionId", script)
        self.assertIn("textContent", script)
        self.assertIn("sw.js?v=51", script)
        self.assertIn("function extractMemoryCandidate(message)", script)
        self.assertIn("profile.name", script)
        self.assertIn("goal.long_term", script)
        self.assertIn("Подтвердить и сохранить", script)
        self.assertIn("user_chat_confirmed_suggestion", script)
        self.assertIn("Ничего не сохранится без твоего подтверждения", script)

    def test_service_worker_precaches_current_chat_asset(self):
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("nexus-pwa-v201", worker)
        self.assertIn("./app.js?v=155", worker)


if __name__ == "__main__":
    unittest.main()
