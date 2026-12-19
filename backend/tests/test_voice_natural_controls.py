import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class NaturalVoiceControlsTests(unittest.TestCase):
    def test_local_speech_applies_live_rate_pitch_and_intensity(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("const liveSettings=readVoiceSettings()", app)
        self.assertIn("plannedRate", app)
        self.assertIn("plannedPitch", app)
        self.assertIn("backend already incorporates the user's settings", app)
        self.assertIn("plannedVolume", app)
        self.assertIn("utterance.rate=Math.max(.5", app)

    def test_voice_settings_can_be_saved_and_reset_from_the_ui(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("voiceSaveSettingsButton", app)
        self.assertIn("voiceResetSettingsButton", app)
        self.assertIn("insertAdjacentElement('afterend',actions)", app)

    def test_device_voice_selection_prefers_installed_high_quality_voices(self):
        app = (ROOT / "web" / "app.js").read_text(encoding="utf-8")
        page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("scoreVersalDeviceVoice", app)
        self.assertIn("enhanced|premium|high quality|neural|natural|siri", app)
        self.assertIn("voiceschanged", app)
        self.assertIn("await speakWithDeviceSynth(data.plan)", app)
        self.assertIn("voiceDeviceVoiceHint", page)

    def test_frontend_cache_versions_are_updated(self):
        worker = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
        self.assertIn("nexus-pwa-v231", worker)
        self.assertIn("./app.js?v=167", worker)


if __name__ == "__main__":
    unittest.main()
