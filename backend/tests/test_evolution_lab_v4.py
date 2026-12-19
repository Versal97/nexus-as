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
            result = engine.run_council(
                engine.CouncilIn(objective="Улучшить надёжность API VERSAL"),
                {"type": "service"},
            )
        self.assertEqual(len(result["report"]["perspectives"]), 3)
        self.assertFalse(result["private_conversation_data_used"])
        self.assertEqual(engine.list_experiments()["count"], 1)
        self.assertEqual(engine.list_experiments()["items"][0]["status"], "proposed")

    def test_result_requires_metric_for_final_decision(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=self.fake_response))
        with patch.object(engine, "client", fake_client):
            result = engine.run_council(engine.CouncilIn(), {"type": "service"})
        with self.assertRaises(HTTPException) as error:
            engine.record_experiment_result(result["experiment_id"], engine.ExperimentResultIn(
                status="validated", observed_result="Прошло", evidence="Лог CI", metric_value=""
            ))
        self.assertEqual(error.exception.status_code, 422)
        updated = engine.record_experiment_result(
            result["experiment_id"],
            engine.ExperimentResultIn(
                status="validated", observed_result="Все тесты прошли",
                evidence="Ссылка на CI run и лог", metric_value="100%",
            ),
            {"type": "service"},
        )
        self.assertEqual(updated["status"], "validated")

    def test_council_accepts_markdown_fenced_json(self):
        original = self.fake_response
        def fenced_response(**kwargs):
            result = original(**kwargs)
            return SimpleNamespace(output_text="```json\n" + result.output_text + "\n```")
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=fenced_response))
        with patch.object(engine, "client", fake_client):
            result = engine.run_council(
                engine.CouncilIn(objective="Проверить формат ответа совета"),
                {"type": "service"},
            )
        self.assertEqual(len(result["report"]["perspectives"]), 3)

    def test_user_experiments_are_isolated_and_foreign_updates_are_hidden(self):
        fake_client = SimpleNamespace(responses=SimpleNamespace(create=self.fake_response))
        user_a = {"type": "user", "user_id": "account-a"}
        user_b = {"type": "user", "user_id": "account-b"}
        with patch.object(engine, "client", fake_client):
            experiment_a = engine.run_council(
                engine.CouncilIn(objective="Улучшить безопасность аккаунта A"), user_a
            )
            experiment_b = engine.run_council(
                engine.CouncilIn(objective="Улучшить скорость аккаунта B"), user_b
            )

        visible_a = engine.list_experiments(principal=user_a)
        visible_b = engine.list_experiments(principal=user_b)
        self.assertEqual([item["id"] for item in visible_a["items"]], [experiment_a["experiment_id"]])
        self.assertEqual([item["id"] for item in visible_b["items"]], [experiment_b["experiment_id"]])
        self.assertEqual(
            [item["name"] for item in engine.list_experiment_evidence(user_a)],
            ["API smoke tests"],
        )
        self.assertEqual(
            [item["name"] for item in engine.list_experiment_evidence(user_b)],
            ["API smoke tests"],
        )
        with self.assertRaises(HTTPException) as error:
            engine.record_experiment_result(
                experiment_a["experiment_id"],
                engine.ExperimentResultIn(
                    status="validated", observed_result="Чужая запись",
                    evidence="Чужое доказательство", metric_value="100%",
                ),
                user_b,
            )
        self.assertEqual(error.exception.status_code, 404)
        updated = engine.record_experiment_result(
            experiment_a["experiment_id"],
            engine.ExperimentResultIn(
                status="validated", observed_result="Проверено владельцем",
                evidence="Собственный CI", metric_value="100%",
            ),
            user_a,
        )
        self.assertEqual(updated["status"], "validated")

    def test_existing_unowned_records_are_migrated_to_legacy_scope(self):
        legacy_db = sqlite3.connect(":memory:")
        legacy_db.row_factory = sqlite3.Row
        legacy_db.executescript("""
            CREATE TABLE evolution_lab_reviews (
                id TEXT PRIMARY KEY, objective TEXT NOT NULL,
                review_json TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE evolution_experiments (
                id TEXT PRIMARY KEY, review_id TEXT NOT NULL, name TEXT NOT NULL,
                hypothesis TEXT NOT NULL, metric TEXT NOT NULL, method TEXT NOT NULL,
                success_threshold TEXT NOT NULL, status TEXT NOT NULL,
                observed_result TEXT NOT NULL DEFAULT '', evidence TEXT NOT NULL DEFAULT '',
                metric_value TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            INSERT INTO evolution_lab_reviews VALUES ('old-review','Старая цель','{}','2026-01-01');
            INSERT INTO evolution_experiments (
                id,review_id,name,hypothesis,metric,method,success_threshold,status,created_at,updated_at
            ) VALUES ('old-exp','old-review','Legacy','Legacy','Legacy','Legacy','Legacy','validated','2026-01-01','2026-01-01');
        """)
        with patch.object(engine, "connect", return_value=legacy_db):
            engine.init_evolution_lab_db()
            row = legacy_db.execute(
                "SELECT owner_id FROM evolution_experiments WHERE id='old-exp'"
            ).fetchone()
            review = legacy_db.execute(
                "SELECT owner_id FROM evolution_lab_reviews WHERE id='old-review'"
            ).fetchone()
            user_evidence = engine.list_experiment_evidence(
                {"type": "user", "user_id": "account-a"}
            )
            service_evidence = engine.list_experiment_evidence({"type": "service"})
        self.assertEqual(row["owner_id"], "legacy")
        self.assertEqual(review["owner_id"], "legacy")
        self.assertEqual(user_evidence, [])
        self.assertEqual([item["name"] for item in service_evidence], ["Legacy"])
        legacy_db.close()

    def test_missing_model_returns_503(self):
        with patch.object(engine, "client", None):
            with self.assertRaises(HTTPException) as error:
                engine.run_council(engine.CouncilIn())
        self.assertEqual(error.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
