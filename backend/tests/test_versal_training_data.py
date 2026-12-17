import json
import tempfile
import unittest
from pathlib import Path

from scripts.versal_training_data import load_jsonl, split_dataset, validate_example


class TrainingDataTests(unittest.TestCase):
    def example(self, n):
        return {"messages": [
            {"role": "user", "content": f"Вопрос {n}?"},
            {"role": "assistant", "content": f"Проверенный ответ {n}."},
        ]}

    def test_valid_example_normalizes_whitespace(self):
        item = {"messages": [
            {"role": "user", "content": " вопрос "},
            {"role": "assistant", "content": " ответ "},
        ]}
        self.assertEqual(validate_example(item)["messages"][0]["content"], "вопрос")

    def test_rejects_tool_role_and_extra_fields(self):
        with self.assertRaises(ValueError):
            validate_example({"messages": [
                {"role": "tool", "content": "x"},
                {"role": "assistant", "content": "y"},
            ]})

    def test_rejects_assistant_without_user_turn(self):
        with self.assertRaises(ValueError):
            validate_example({"messages": [
                {"role": "assistant", "content": "first"},
                {"role": "assistant", "content": "second"},
            ]})

    def test_deduplicates_before_minimum_count(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            rows = [self.example(i) for i in range(10)]
            path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows + rows[:1]),
                            encoding="utf-8")
            self.assertEqual(len(load_jsonl(path)), 10)

    def test_requires_ten_unique_examples(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.jsonl"
            path.write_text("\n".join(json.dumps(self.example(i)) for i in range(9)),
                            encoding="utf-8")
            with self.assertRaises(ValueError):
                load_jsonl(path)

    def test_split_is_deterministic_disjoint_and_prompt_grouped(self):
        rows = [self.example(i) for i in range(20)]
        rows.extend([
            {"messages": [
                {"role": "user", "content": "  ОДИНАКОВЫЙ   запрос "},
                {"role": "assistant", "content": "Ответ вариант A."},
            ]},
            {"messages": [
                {"role": "user", "content": "одинаковый запрос"},
                {"role": "assistant", "content": "Ответ вариант B."},
            ]},
        ])
        train_a, valid_a = split_dataset(rows)
        train_b, valid_b = split_dataset(list(reversed(rows)))
        self.assertEqual(train_a, train_b)
        self.assertEqual(valid_a, valid_b)
        self.assertFalse({json.dumps(x, sort_keys=True) for x in train_a} &
                         {json.dumps(x, sort_keys=True) for x in valid_a})
        train_prompts = {
            tuple(" ".join(m["content"].casefold().split()) for m in row["messages"] if m["role"] == "user")
            for row in train_a
        }
        valid_prompts = {
            tuple(" ".join(m["content"].casefold().split()) for m in row["messages"] if m["role"] == "user")
            for row in valid_a
        }
        self.assertFalse(train_prompts & valid_prompts)

    def test_split_rejects_single_prompt_group(self):
        rows = [
            {"messages": [
                {"role": "user", "content": "same prompt"},
                {"role": "assistant", "content": f"Answer {i}"},
            ]}
            for i in range(10)
        ]
        with self.assertRaises(ValueError):
            split_dataset(rows)


if __name__ == "__main__":
    unittest.main()
