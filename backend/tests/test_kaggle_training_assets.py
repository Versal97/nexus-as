import json
import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TRAINING = ROOT / "training" / "kaggle"


class KaggleTrainingAssetsTests(unittest.TestCase):
    def test_training_script_is_valid_python(self):
        source = (TRAINING / "train_lora.py").read_text(encoding="utf-8")
        ast.parse(source)

    def test_kernel_is_private_and_requests_free_gpu(self):
        metadata = json.loads((TRAINING / "kernel-metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["is_private"], "true")
        self.assertEqual(metadata["enable_gpu"], "true")
        self.assertEqual(metadata["machine_shape"], "NvidiaTeslaT4")
        self.assertEqual(metadata["kernel_type"], "script")

    def test_training_is_not_wired_to_production_promotion(self):
        source = (TRAINING / "train_lora.py").read_text(encoding="utf-8")
        self.assertIn('"production_promotion": False', source)
        self.assertIn('"promotion_status": "candidate_only_not_approved"', source)
        self.assertNotIn("OPENAI_API_KEY", source)
        self.assertNotIn("NEXUS_API", source)


if __name__ == "__main__":
    unittest.main()
