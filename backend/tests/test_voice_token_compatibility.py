import unittest
from pathlib import Path

from fastapi import HTTPException

from backend.app.main import _voice_owner_id


class VoiceTokenCompatibilityTests(unittest.TestCase):
    def test_service_token_has_stable_legacy_voice_owner(self):
        self.assertEqual(_voice_owner_id({"type": "service"}), "service-token-owner")

    def test_account_voice_profiles_remain_user_scoped(self):
        self.assertEqual(_voice_owner_id({"type": "user", "user_id": "user-123"}), "user-123")

    def test_unknown_principal_is_rejected(self):
        with self.assertRaises(HTTPException) as raised:
            _voice_owner_id({"type": "anonymous"})
        self.assertEqual(raised.exception.status_code, 403)

    def test_designed_voice_save_uses_resolved_owner_for_all_storage(self):
        source = (Path(__file__).parents[1] / "app" / "main.py").read_text(encoding="utf-8")
        start = source.index("def save_designed_voice(")
        end = source.index("\ndef _synthesize_elevenlabs_speech", start)
        save_function = source[start:end]
        self.assertIn("owner_id = _voice_owner_id(principal)", save_function)
        self.assertGreaterEqual(save_function.count("(owner_id,"), 2)
        self.assertNotIn('principal["user_id"]', save_function)


if __name__ == "__main__":
    unittest.main()
