import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import evolution_lab_v4 as engine


class EvolutionLabV4Tests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(engine, "connect", self.connect)
        self.patch_connect.start()
        engine.init_evolution_lab_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def fake_response(self, **kwargs):
        if "председатель совета" in kwargs.get("instructions", ""):
            payload = {
                "title": "Согласованный план",
                "consensus": "Сначала измерить стабильность.",
                "disagreements": ["Разный приоритет стоимости и скорости."],
                "experiment": {"name": "API smoke tests", "hypothesis": "Smoke-тесты обнаружат регрессии.", "metric": "Доля успешных критических маршрутов", "method": "Запускать набор тестов в CI.", "success_threshold": "100% критических маршрутов проходят."}
            }
        else:
            payload = {
                "assessment": "Нужна проверяемая метрика.",
                "risks": ["Ложноположительный результат."],
                "experiment": {"name": "API smoke tests", "hypothesis": "Smoke-тесты обнаружат регрессии.", "metric": "Доля успешных критических маршрутов", "method": "Запускать набор тестов в CI.", "success_threshold": "100% критических маршрутов проходят."}
            }
        return SimpleNamespace(output_text=json.dumps(payload, ensure_ascii=False))

    def test_council_perspectives_create_persisted_experiment(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=self.fake_response))
        with patch.object(engine, "client", fake_client):
            result = engine.run_council(engine.CouncilIn(objective="Улучшить надёжность API VERSAL"))
        self.assertEqual(len(result["report"]["perspectives"]), 3)
        self.assertFalse(result["private_conversation_data_used"])
        self.assertEqual(engine.list_experiments()["count"], 1)
        self.assertEqual(engine.list_experiments()["items"][0]["status"], "proposed")

    def test_result_requires_metric_for_final_decision(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=self.fake_response))
        with patch.object(engine, "client", fake_client):
            result = engine.run_council(engine.CouncilIn())
        with self.assertRaises(HTTPException) as error:
            engine.record_experiment_result(result["experiment_id"], engine.ExperimentResultIn(
                status="validated", observed_result="Прошло", evidence="Лог CI", metric_value=""
            ))
        self.assertEqual(error.exception.status_code, 422)
        updated = engine.record_experiment_result(result["experiment_id"], engine.ExperimentResultIn(
            status="validated", observed_result="Все тесты прошли", evidence="Ссылка на CI run и лог", metric_value="100%"
        ))
        self.assertEqual(updated["status"], "validated")

    def test_council_accepts_markdown_fenced_json(self):
        original = self.fake_response
        def fenced_response(**kwargs):
            result = original(**kwargs)
            return SimpleNamespace(output_text="```json\\n" + result.output_text + "\\n```")
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=fenced_response))
        with patch.object(engine, "client", fake_client):
            result = engine.run_council(engine.CouncilIn(objective="Проверить формат ответа совета"))
        self.assertEqual(len(result["report"]["perspectives"]), 3)

    def test_missing_model_returns_503(self):
        with patch.object(engine, "client", None):
            with self.assertRaises(HTTPException) as error:
                engine.run_council(engine.CouncilIn())
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
