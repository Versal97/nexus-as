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
        self.assertIn("(?:\\s*[:—-]\\s*|\\s+)", app)
        self.assertIn("parseVoiceCreationCommand", app)

    def test_device_voice_selection_and_explicit_camera_controls(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("function refreshDeviceVoiceOptions()", app)
        self.assertIn("device_voice_name:deviceVoice?.name||''", app)
        self.assertIn("requestedDeviceLang", app)
        self.assertIn('id="voiceDeviceSelect"', page)
        self.assertIn('id="voiceVisionAuto"', page)
        self.assertIn('id="voiceVisionSnapshot"', page)
        self.assertIn("voiceVisionAuto.checked=storageGet(voiceVisionAutoKey)==='true'", app)
        self.assertIn("setInterval(analyzeVoiceVisionFrame,20000)", app)
        self.assertIn("if(!voiceVisionAuto?.checked)return false", app)
        self.assertIn("Date.now()-voiceVisionLastAt<2*60*1000", app)
        self.assertIn("app.js?v=159", page)
        self.assertIn("nexus-pwa-v221", worker)

    def test_chat_answers_vision_questions_only_from_fresh_explicit_camera_observations(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const asksAboutVision=", app)
        self.assertIn("if(asksAboutVision&&visionStream&&visionAnalyzeFrame&&!visionBusy)", app)
        self.assertIn("visionLastDescription=String(result.description||'').slice(0,4000)", app)
        self.assertIn("Date.now()-visionLastAt<2*60*1000", app)
        self.assertIn("Date.now()-voiceVisionLastAt<2*60*1000", app)
        self.assertIn("Состояние зрения: свежего анализа камеры сейчас нет", app)
        self.assertIn("не придумывай содержимое кадра", app)
        self.assertIn("voiceVisionAuto.checked=storageGet(voiceVisionAutoKey)==='true'", app)

    def test_camera_is_not_started_automatically_without_opt_in(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        start = app.index("async function startVoiceVision()")
        end = app.index("function stopVoiceVision()", start)
        self.assertIn("if(!voiceVisionAuto?.checked)return false", app[start:end])
        self.assertNotIn("setInterval(analyzeVoiceVisionFrame,7000)", app)

    def test_voice_design_understands_more_than_gender_and_speed(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const highPitch=", app)
        self.assertIn("const lowPitch=", app)
        self.assertIn("const softTimbre=", app)
        self.assertIn("const brightTimbre=", app)
        for emotion in ("'happy'", "'sad'", "'angry'", "'fearful'", "'surprised'"):
            self.assertIn(emotion, app)
