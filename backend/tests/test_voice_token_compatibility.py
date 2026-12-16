import unittest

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


if __name__ == "__main__":
    unittest.main()
