import json
import tempfile
import unittest
from pathlib import Path

from backend.training.lora_trainer import load_training_records


class LoraTrainerDataTests(unittest.TestCase):
    def write_jsonl(self, rows):
        handle = tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False)
        with handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        return Path(handle.name)

    def test_loads_valid_approved_export_shape(self):
        path = self.write_jsonl([{"messages": [
            {"role": "user", "content": "Привет"},
            {"role": "assistant", "content": "Здравствуйте"},
        ]} for _ in range(10)])
        try:
            self.assertEqual(len(load_training_records(path)), 10)
        finally:
            path.unlink()

    def test_rejects_small_dataset(self):
        path = self.write_jsonl([{"messages": [
            {"role": "user", "content": "Привет"},
            {"role": "assistant", "content": "Здравствуйте"},
        ]}])
        try:
            with self.assertRaisesRegex(ValueError, "At least 10"):
                load_training_records(path)
        finally:
            path.unlink()

    def test_rejects_missing_assistant_target(self):
        path = self.write_jsonl([{"messages": [
            {"role": "user", "content": "Привет"},
            {"role": "assistant", "content": "Здравствуйте"},
        ]} for _ in range(9)] + [{"messages": [
            {"role": "user", "content": "Вопрос"},
            {"role": "user", "content": "Уточнение"},
        ]}])
        try:
            with self.assertRaisesRegex(ValueError, "final message"):
                load_training_records(path)
        finally:
            path.unlink()


if __name__ == "__main__":
    unittest.main()
