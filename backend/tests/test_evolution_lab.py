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
        self.assertTrue(steps["checks"]["has_three_steps"])

    def test_status_is_explicit_about_non_training_and_manual_promotion(self):
        with patch.object(lab, "client", None):
            result = lab.evolution_status()
        self.assertFalse(result["capabilities"]["automatic_weight_training"])
        self.assertFalse(result["capabilities"]["automatic_production_promotion"])
        self.assertTrue(result["capabilities"]["human_approval_required"])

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
            {"model": lab.MODEL, "score": 0.6, "passed": 2, "total": 5, "results": []},
            {"model": "gpt-6.2-sol", "score": 0.8, "passed": 4, "total": 5, "results": []},
        ])
        with patch.object(lab, "client", object()), patch.object(lab, "_run_suite", side_effect=lambda model: next(scores)):
            result = lab.run_benchmark(lab.BenchmarkIn(candidate_model="gpt-6.2-sol"))
        self.assertEqual(result["score_delta"], 0.2)
        self.assertFalse(result["production_changed"])
        self.assertEqual(lab.evolution_history(session_id="default", limit=20)["count"], 1)


if __name__ == "__main__":
    unittest.main()
