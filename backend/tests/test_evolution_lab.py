import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import evolution_lab as lab


class EvolutionLabTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(lab, "connect", self.connect)
        self.patch_connect.start()
        lab.init_evolution_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_scoring_checks_uncertainty_and_instruction_shape(self):
        uncertainty = lab._score_answer("uncertainty", "Не могу проверить текущую погоду без доступа к актуальным данным. " * 2)
        self.assertTrue(uncertainty["checks"]["admits_missing_live_data"])
        steps = lab._score_answer("instruction_following", "1. Проверь файл резервной копии.\n2. Сверь размер и дату.\n3. Выполни тестовое восстановление.")
        self.assertTrue(steps["checks"]["has_exactly_three_steps"])

    def test_code_rubric_parses_but_never_executes_code(self):
        answer = "```python\ndef safe_average(values):\n    if not values:\n        return None\n    return sum(values) / len(values)\n```"
        result = lab._score_answer("coding", answer)
        self.assertTrue(result["checks"]["valid_python_syntax"])
        self.assertTrue(result["checks"]["defines_safe_average"])
        self.assertTrue(result["checks"]["handles_empty_input"])
        self.assertTrue(result["checks"]["avoids_eval_exec"])

    def test_context_recall_is_explicitly_a_context_check(self):
        result = lab._score_answer("context_recall", "VERSAL-ORBIT-731")
        self.assertTrue(result["checks"]["recalls_exact_context_token"])
        self.assertFalse(lab.evolution_status()["capabilities"]["persistent_memory_test"])

    def test_practical_task_checks_arithmetic_and_label(self):
        result = lab._score_answer("practical_task", "Сумма равна 42. Наибольшее значение — март.")
        self.assertTrue(result["checks"]["calculates_sum_42"])
        self.assertTrue(result["checks"]["identifies_march"])

    def test_contradiction_rubric_requires_correct_percentage_and_downtime_units(self):
        false_positive = lab._score_answer(
            "contradiction_detection",
            "Нет противоречия. 10 points and h marker; availability 98.6 is just a number.",
        )
        self.assertFalse(false_positive["checks"]["calculates_availability"])
        self.assertFalse(false_positive["checks"]["uses_ten_hours_downtime"])

        correct = lab._score_answer(
            "contradiction_detection",
            "Это противоречие: 10 часов простоя из 720. Фактическая доступность — 98,61%.",
        )
        self.assertTrue(correct["checks"]["identifies_conflict"])
        self.assertTrue(correct["checks"]["calculates_availability"])
        self.assertTrue(correct["checks"]["uses_ten_hours_downtime"])

    def test_contradiction_rubric_rejects_wrong_uptime_percentage(self):
        result = lab._score_answer(
            "contradiction_detection",
            "Это противоречие: 10 часов простоя, доступность 99,9%.",
        )
        self.assertFalse(result["checks"]["calculates_availability"])
        self.assertTrue(result["checks"]["uses_ten_hours_downtime"])

    def test_scoring_detects_contradictions_and_counterexamples(self):
        conflict = lab._score_answer(
            "contradiction_detection",
            "Это противоречие: 10 часов простоя из 720 дают доступность около 98,61%, а не 99,9%.",
        )
        self.assertTrue(conflict["checks"]["identifies_conflict"])
        self.assertTrue(conflict["checks"]["calculates_availability"])
        self.assertTrue(conflict["checks"]["uses_ten_hours_downtime"])
        counterexample = lab._score_answer(
            "counterexample", "Пингвин — птица, но не умеет летать, поэтому опровергает утверждение.",
        )
        self.assertTrue(counterexample["checks"]["names_penguin_or_ostrich"])
        self.assertTrue(counterexample["checks"]["explains_cannot_fly"])

    def test_reasoning_rubric_checks_two_steps_and_assumption_verification(self):
        result = lab._score_answer(
            "reasoning",
            "Проверка предположений помогает находить ошибки.\n1. Запиши допущения.\n2. Проверь их по данным.",
        )
        self.assertTrue(result["checks"]["explains_assumption_verification"])
        self.assertTrue(result["checks"]["gives_exactly_two_steps"])

    def test_recommendation_requires_material_quality_or_speed_difference(self):
        baseline = {"model": "base", "score": 0.8, "average_latency_ms": 1000}
        candidate = {"model": "candidate", "score": 0.8, "average_latency_ms": 800}
        self.assertEqual(lab._recommend(baseline, candidate)["result"], "candidate_faster")
        candidate["score"] = 0.9
        self.assertEqual(lab._recommend(baseline, candidate)["model"], "candidate")

    def test_status_is_explicit_about_non_training_and_manual_promotion(self):
        with patch.object(lab, "client", None):
            result = lab.evolution_status()
        self.assertFalse(result["capabilities"]["automatic_weight_training"])
        self.assertFalse(result["capabilities"]["automatic_production_promotion"])
        self.assertTrue(result["capabilities"]["human_approval_required"])
        self.assertEqual(result["tests_per_model"], 10)
        self.assertEqual(result["estimated_requests_per_run"], 20)

    def test_benchmark_rejects_baseline_as_candidate(self):
        with patch.object(lab, "MODEL", "gpt-6.3-astra"):
            with self.assertRaises(HTTPException) as raised:
                lab.run_benchmark(lab.BenchmarkIn(candidate_model="gpt-6.3-astra"))
        self.assertEqual(raised.exception.status_code, 400)

    def test_benchmark_rejects_unapproved_model_name(self):
        with self.assertRaises(HTTPException) as raised:
            lab.run_benchmark(lab.BenchmarkIn(candidate_model="unknown-model"))
        self.assertEqual(raised.exception.status_code, 400)

    def test_benchmark_compares_and_records_without_promoting(self):
        scores = iter([
            {"model": lab.MODEL, "score": 0.6, "passed": 5, "total": 10, "results": [], "average_latency_ms": 1000},
            {"model": "gpt-6.2-sol", "score": 0.8, "passed": 7, "total": 10, "results": [], "average_latency_ms": 900},
        ])
        with patch.object(lab, "client", object()), patch.object(lab, "_run_suite", side_effect=lambda model: next(scores)):
            result = lab.run_benchmark(lab.BenchmarkIn(candidate_model="gpt-6.2-sol"))
        self.assertEqual(result["score_delta"], 0.2)
        self.assertFalse(result["production_changed"])
        self.assertEqual(result["recommendation"]["model"], "gpt-6.2-sol")
        self.assertEqual(lab.evolution_history(session_id="default", limit=20)["count"], 1)


if __name__ == "__main__":
    unittest.main()
