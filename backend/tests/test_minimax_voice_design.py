import unittest
from pathlib import Path

from backend.app.main import SpeechIn, VoiceProfileIn, VoiceDesignIn


ROOT = Path(__file__).parents[1]


class MiniMaxVoiceDesignTests(unittest.TestCase):
    def test_custom_provider_voice_ids_are_accepted_by_speech_and_profiles(self):
        custom_id = "custom-voice-id-123456"
        speech = SpeechIn(text="Привет", engine="minimax", minimax_voice_id=custom_id)
        profile = VoiceProfileIn(name="VERSAL", concept="Оригинальный голос с глубоким тёплым тембром", engine="minimax", minimax_voice_id=custom_id)
        self.assertEqual(speech.minimax_voice_id, custom_id)
        self.assertEqual(profile.minimax_voice_id, custom_id)

    def test_design_input_is_bounded_for_minimax_preview_limit(self):
        body = VoiceDesignIn(voice_description="Тёплый, спокойный, уверенный оригинальный голос", preview_text="Здравствуйте! " * 10)
        self.assertLessEqual(len(body.preview_text), 500)
        with self.assertRaises(Exception):
            VoiceDesignIn(voice_description="слишком коротко", preview_text="Привет")

    def test_backend_uses_exact_minimax_voice_design_endpoint_and_safe_preview(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index('def design_minimax_voice(')
        end = source.index('@app.post("/v1/audio/voices/minimax/save"', start)
        design = source[start:end]
        self.assertIn("https://fal.run/fal-ai/minimax/voice-design", design)
        self.assertIn('"prompt": body.voice_description', design)
        self.assertIn('"preview_text": body.preview_text', design)
        self.assertIn('"enable_safety_checker": True', design)
        self.assertIn('"minimax:" + custom_voice_id', design)
        self.assertIn('parsed.scheme != "https"', design)
        self.assertIn('parsed.hostname.endswith(".fal.media")', design)
        self.assertIn('require_cloud_tts_disabled("minimax")', design)
        elevenlabs_save = source[source.index("def save_designed_voice("):source.index("@app.post(\"/v1/audio/voices/minimax/design\"")]
        self.assertIn('startswith("minimax:")', elevenlabs_save)

    def test_saving_requires_owned_unexpired_unused_minimax_preview(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index('def save_minimax_voice(')
        end = source.index('\ndef _synthesize_elevenlabs_speech', start)
        save = source[start:end]
        for marker in (
            "owner_id = _voice_owner_id(principal)",
            "created_at >= ?",
            'if preview["used"]:',
            'stored_id.startswith("minimax:")',
            "SET used = 1",
            "claim.rowcount != 1",
            "created_at >= ?",
            "engine",
            "'minimax'",
        ):
            self.assertIn(marker, save)

    def test_minimax_synthesis_uses_persisted_custom_voice_id(self):
        source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('"voice_id": body.minimax_voice_id', source)
        app = (ROOT.parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("engine:profile&&['minimax','elevenlabs'].includes(profile.engine)?profile.engine:settings.engine", app)
        self.assertIn("minimax_voice_id:profile?.minimax_voice_id||settings.minimax_voice_id", app)

    def test_ui_requires_explicit_save_after_preview(self):
        app = (ROOT.parent / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("/v1/audio/voices/minimax/design", app)
        self.assertIn("/v1/audio/voices/minimax/save", app)
        self.assertIn("save.textContent='Сохранить этот нейроголос'", app)
        self.assertIn("save.addEventListener('click'", app)
        self.assertIn("!voiceCloudConsent?.checked", app)


if __name__ == "__main__":
    unittest.main()
