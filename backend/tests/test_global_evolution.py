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
            result = engine.global_strategy(
                engine.GlobalStrategyIn(focus="Надёжность и интеллект"),
                {"type": "service"},
            )
        self.assertFalse(result["private_conversation_data_used"])
        self.assertFalse(result["code_executed"])
        self.assertEqual(result["report"]["priorities"][0]["horizon"], "now")
        history = engine.global_strategy_history(principal={"type": "service"})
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
        raw = "```json\n" + json.dumps(report, ensure_ascii=False) + "\n```"
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text=raw)))
        with patch.object(engine, "client", fake_client):
            result = engine.global_strategy(engine.GlobalStrategyIn(), {"type": "service"})
        self.assertEqual(result["report"]["title"], "План развития")

    def test_strategy_history_isolated_between_accounts(self):
        report = {
            "title": "Изолированный отчёт",
            "summary": "Проверка изоляции.",
            "priorities": [{
                "name": "Проверка", "rationale": "Изоляция данных.",
                "next_step": "Проверить владельца.", "horizon": "now",
                "success_measure": "Нет чужих записей.", "risk": "Низкий.",
            }],
        }
        users = [
            {"type": "user", "user_id": "account-a"},
            {"type": "user", "user_id": "account-b"},
        ]
        for index, principal in enumerate(users):
            with patch.object(engine, "client", SimpleNamespace(
                responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(
                    output_text=json.dumps({**report, "title": f"Отчёт {index}"}, ensure_ascii=False)
                ))
            )):
                engine.global_strategy(engine.GlobalStrategyIn(focus=f"Фокус {index}"), principal)

        history_a = engine.global_strategy_history(principal=users[0])
        history_b = engine.global_strategy_history(principal=users[1])
        service_history = engine.global_strategy_history(principal={"type": "service"})
        self.assertEqual(history_a["count"], 1)
        self.assertEqual(history_a["items"][0]["focus"], "Фокус 0")
        self.assertEqual(history_b["count"], 1)
        self.assertEqual(history_b["items"][0]["focus"], "Фокус 1")
        self.assertEqual(service_history["count"], 2)

    def test_legacy_strategy_history_is_hidden_from_user_accounts(self):
        legacy_db = sqlite3.connect(":memory:")
        legacy_db.row_factory = sqlite3.Row
        legacy_db.executescript("""
            CREATE TABLE global_evolution_assessments (
                id TEXT PRIMARY KEY, model TEXT NOT NULL, focus TEXT NOT NULL,
                report_json TEXT NOT NULL, created_at TEXT NOT NULL
            );
            INSERT INTO global_evolution_assessments
                VALUES ('old-id','model','private legacy focus','{}','2026-01-01');
        """)
        with patch.object(engine, "connect", return_value=legacy_db):
            engine.init_global_evolution_db()
            row = legacy_db.execute(
                "SELECT owner_id FROM global_evolution_assessments WHERE id='old-id'"
            ).fetchone()
            user_history = engine.global_strategy_history(
                principal={"type": "user", "user_id": "account-a"}
            )
            service_history = engine.global_strategy_history(principal={"type": "service"})
        self.assertEqual(row["owner_id"], "legacy")
        self.assertEqual(user_history["count"], 0)
        self.assertEqual(service_history["count"], 1)
        legacy_db.close()

    def test_missing_model_returns_503(self):
        with patch.object(engine, "client", None):
            with self.assertRaises(HTTPException) as error:
                engine.global_strategy(engine.GlobalStrategyIn(), {"type": "service"})
        self.assertEqual(error.exception.status_code, 503)

    def test_invalid_model_output_is_rejected(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kwargs: SimpleNamespace(output_text='{"title":"x"}')))
        with patch.object(engine, "client", fake_client):
            with self.assertRaises(HTTPException) as error:
                engine.global_strategy(engine.GlobalStrategyIn(), {"type": "service"})
        self.assertEqual(error.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
