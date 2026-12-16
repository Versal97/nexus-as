import unittest
from unittest.mock import patch
from fastapi import HTTPException
from backend.app import multimodal_bridge

class MultimodalBridgeTests(unittest.TestCase):
    def test_image_description_is_persisted_as_hypothesis(self):
        with patch.object(multimodal_bridge, "add_observation", return_value={"saved": True, "observation_id": 41}) as add:
            result = multimodal_bridge.persist_derived_observation("s1", "image", "На столе стоит чашка.")
        self.assertEqual(result["observation_id"], 41)
        body = add.call_args.args[0]
        self.assertEqual(body.session_id, "s1")
        self.assertEqual(body.source, "vision_model")
        self.assertEqual(body.evidence, "hypothesis")
        self.assertIn("не исходный файл", body.content)

    def test_audio_transcript_is_persisted_as_hypothesis(self):
        with patch.object(multimodal_bridge, "add_observation", return_value={"saved": True, "observation_id": 42}) as add:
            result = multimodal_bridge.persist_derived_observation("s2", "audio", "Пользователь сказал привет.")
        self.assertEqual(result["observation_id"], 42)
        self.assertEqual(add.call_args.args[0].source, "speech_transcription")

    def test_empty_content_is_rejected(self):
        with self.assertRaises(HTTPException):
            multimodal_bridge.persist_derived_observation("s1", "image", "   ")

    def test_unknown_modality_is_rejected(self):
        with self.assertRaises(HTTPException):
            multimodal_bridge.persist_derived_observation("s1", "video", "frame")

if __name__ == "__main__":
    unittest.main()
