import json
import os
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from backend.app import global_evolution as engine


class GlobalEvolutionTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(engine, "connect", self.connect)
        self.patch_connect.start()
        engine.init_global_evolution_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_strategy_uses_metadata_and_persists_report(self):
        report = {
            "title": "План развития",
            "summary": "Укрепить проверяемость и координацию.",
            "priorities": [{
                "name": "Проверка API",
                "rationale": "Нужны интеграционные доказательства.",
                "next_step": "Добавить smoke-тесты.",
                "horizon": "now",
                "success_measure": "Все критические маршруты проверяются CI.",
                "risk": "Низкий риск при тестовой БД.",
            }],
        }
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text=json.dumps(report, ensure_ascii=False))))
        with patch.object(engine, "client", fake_client):
            result = engine.global_strategy(engine.GlobalStrategyIn(focus="Надёжность и интеллект"))
        self.assertFalse(result["private_conversation_data_used"])
        self.assertFalse(result["code_executed"])
        self.assertEqual(result["report"]["priorities"][0]["horizon"], "now")
        history = engine.global_strategy_history()
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["report"]["title"], "План развития")

    def test_strategy_accepts_markdown_fenced_json(self):
        report = {
            "title": "План развития",
            "summary": "Проверяемый план.",
            "priorities": [{
                "name": "Проверка CI", "rationale": "Нужны доказательства.",
                "next_step": "Подключить Actions.", "horizon": "now",
                "success_measure": "CI green", "risk": "Сбой внешней сети."
            }]
        }
        raw = "```json\\n" + json.dumps(report, ensure_ascii=False) + "\\n```"
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text=raw)))
        with patch.object(engine, "client", fake_client):
            result = engine.global_strategy(engine.GlobalStrategyIn())
        self.assertEqual(result["report"]["title"], "План развития")

    def test_missing_model_returns_503(self):
        with patch.object(engine, "client", None):
            with self.assertRaises(HTTPException) as error:
                engine.global_strategy(engine.GlobalStrategyIn())
        self.assertEqual(error.exception.status_code, 503)

    def test_invalid_model_output_is_rejected(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text='{"title":"x"}')))
        with patch.object(engine, "client", fake_client):
            with self.assertRaises(HTTPException) as error:
                engine.global_strategy(engine.GlobalStrategyIn())
        self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
