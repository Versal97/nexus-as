import unittest
from unittest.mock import patch

from fastapi import HTTPException

from backend.app import main


class AudioTranscriptionSessionSecurityTests(unittest.TestCase):
    def test_user_cannot_transcribe_into_another_or_unsigned_session(self):
        principal = {"type": "user", "user_id": "account-a"}
        with patch.object(main, "verify_signed_session_id", return_value=False) as verify:
            with self.assertRaises(HTTPException) as raised:
                main._validate_audio_transcription_session(principal, "forged-session")
        self.assertEqual(raised.exception.status_code, 403)
        verify.assert_called_once_with("forged-session", "account-a")

    def test_user_owned_signed_session_is_accepted(self):
        principal = {"type": "user", "user_id": "account-a"}
        with patch.object(main, "verify_signed_session_id", return_value=True) as verify:
            main._validate_audio_transcription_session(principal, "signed-session")
        verify.assert_called_once_with("signed-session", "account-a")

    def test_service_principal_keeps_internal_compatibility(self):
        with patch.object(main, "verify_signed_session_id") as verify:
            main._validate_audio_transcription_session({"type": "service"}, "internal-session")
        verify.assert_not_called()


if __name__ == "__main__":
    unittest.main()
