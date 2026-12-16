import unittest

from backend.app.meta_architecture import build_meta_architecture_guidance


class MetaArchitectureGuidanceTests(unittest.TestCase):
    def test_guidance_is_multiline_and_contains_core_review_steps(self):
        guidance = build_meta_architecture_guidance("Проверь сложный вывод")
        self.assertIn("\n", guidance)
        self.assertIn("counterexample", guidance)
        self.assertIn("Separate observed facts", guidance)
        self.assertIn("Calibrate confidence", guidance)

    def test_only_available_channels_are_listed(self):
        text_only = build_meta_architecture_guidance("Привет")
        self.assertIn("Available request channels: text.", text_only)
        self.assertNotIn("web research", text_only)
        multimodal = build_meta_architecture_guidance(
            "Что на фото?", has_image=True, web_search=True
        )
        self.assertIn("user-provided image", multimodal)
        self.assertIn("web research", multimodal)

    def test_protocol_does_not_request_private_chain_of_thought(self):
        guidance = build_meta_architecture_guidance("Реши задачу")
        self.assertIn("Do not expose private chain-of-thought", guidance)
        self.assertIn("Do not claim consciousness", guidance)
        self.assertIn("without the required explicit authorization", guidance)


if __name__ == "__main__":
    unittest.main()
