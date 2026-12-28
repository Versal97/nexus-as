import ast
import json
import tempfile
import unittest
from unittest import mock
import contextlib
import io
import sys
from pathlib import Path

from scripts.kaggle.train_lora import load_dataset, main, split_dataset, validate_record


class KaggleLoRATests(unittest.TestCase):
    def example(self, n):
        return {"messages": [
            {"role": "user", "content": f"Вопрос {n}?"},
            {"role": "assistant", "content": f"Проверенный ответ {n}."},
        ]}

    def test_valid_record(self):
        self.assertEqual(validate_record(self.example(1), 1), self.example(1))

    def test_rejects_noncanonical_schema_and_tool_role(self):
        with self.assertRaises(ValueError):
            validate_record({"text": "not accepted"}, 1)
        item = {"messages": [{"role": "tool", "content": "x"}, {"role": "assistant", "content": "y"}]}
        with self.assertRaises(ValueError):
            validate_record(item, 1)

    def test_rejects_direct_identifiers_and_secrets(self):
        for value in ("Contact me at person@example.com", "Bearer abcdefghijklmnopqrstuvwxyz",
                      "Мой пароль: secret123", "+1 202 555 0184"):
            item = {"messages": [
                {"role": "user", "content": "Question"},
                {"role": "assistant", "content": value},
            ]}
            with self.assertRaises(ValueError):
                validate_record(item, 1)

    def test_sensitive_filters_match_real_tokens_and_identifiers(self):
        rejected = (
            "Authorization: Bearer abcdefghijklmnopqrstuvwxyz",
            "sk-abcdefghijklmnopqrstuvwxyz123456",
            "ghp_abcdefghijklmnopqrstuvwxyz123456",
            "password: secret123",
            "api_key=secret-value",
            "Contact person@example.com",
            "Call +1 202 555 0184",
        )
        for value in rejected:
            with self.subTest(value=value):
                item = {"messages": [
                    {"role": "user", "content": "Question"},
                    {"role": "assistant", "content": value},
                ]}
                with self.assertRaises(ValueError):
                    validate_record(item, 1)

    def test_deduplicates_before_minimum_count(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "train.jsonl"
            rows = [self.example(i) for i in range(10)]
            path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows + rows[:1]), encoding="utf-8")
            loaded, counts = load_dataset(path)
            self.assertEqual(len(loaded), 10)
            self.assertEqual(counts["duplicates"], 1)

    def test_minimum_unique_rows(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "train.jsonl"
            path.write_text("\n".join(json.dumps(self.example(i)) for i in range(9)), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_dataset(path)

    def test_deterministic_disjoint_split(self):
        rows = [self.example(i) for i in range(20)]
        a_train, a_valid = split_dataset(rows)
        b_train, b_valid = split_dataset(list(reversed(rows)))
        self.assertEqual(a_train, b_train)
        self.assertEqual(a_valid, b_valid)
        self.assertFalse(set(map(str, a_train)) & set(map(str, a_valid)))

    def test_check_only_preflight_uses_approved_synthetic_seed_without_cuda(self):
        repo_root = Path(__file__).resolve().parents[2]
        dataset = repo_root / "training-data" / "versal_synthetic_seed.jsonl"
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory) / "candidate"
            argv = [
                "train_lora.py", "--dataset", str(dataset), "--check-only",
                "--output", str(output_dir),
            ]
            with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(output):
                self.assertEqual(main(), 0)
        report = json.loads(output.getvalue())
        self.assertTrue(report["preflight_only"])
        self.assertEqual(report["dataset"]["accepted"], 10)
        self.assertEqual(report["production_api_calls"], 0)
        self.assertFalse(report["automatic_promotion"])

    def test_training_script_parses(self):
        source = (Path(__file__).resolve().parents[2] / "scripts/kaggle/train_lora.py").read_text(encoding="utf-8")
        ast.parse(source)


if __name__ == "__main__":
    unittest.main()
