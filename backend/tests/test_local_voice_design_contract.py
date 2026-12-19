import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class LocalVoiceDesignContractTests(unittest.TestCase):
    def test_free_custom_voice_design_is_available_without_cloud_provider(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("function designLocalVoice(name,concept)", app)
        self.assertIn("function saveLocalVoiceProfile(name,concept)", app)
        self.assertIn("versal_custom_voice_profiles_v1", app)
        self.assertIn("local_only:true", app)
        self.assertIn("readLocalVoiceProfiles()", app)
        self.assertIn("if(readVoiceSettings().engine==='browser')return saveLocalVoiceProfile", app)
        self.assertIn("app.js?v=158", page)
        self.assertIn("./app.js?v=158", worker)
        self.assertIn("nexus-pwa-v220", worker)

    def test_local_voice_profiles_are_labeled_as_device_synthesis_not_new_neural_weights(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("использует системный голос iOS", app)
        self.assertIn("Авторский профиль VERSAL", app)
        self.assertIn("persistLocalVoiceProfiles", app)
        self.assertIn("customVoiceProfiles=[...local,...remote.filter", app)

    def test_voice_commands_accept_natural_language_without_a_colon(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("(?:\\\\s*[:—-]\\\\s*|\\\\s+)", app)
        self.assertIn("parseVoiceCreationCommand", app)
