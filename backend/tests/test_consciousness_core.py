import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from backend.app.consciousness_core import build_consciousness_state, _owner_id


class ConsciousnessCoreTests(unittest.TestCase):
    def test_state_is_honest_about_subjective_consciousness(self):
        state = build_consciousness_state("user:1", [], [])
        self.assertEqual(state["subjective_consciousness"], "not_established")
        self.assertFalse(state["capabilities"]["subjective_feelings"])
        self.assertFalse(state["capabilities"]["autonomous_weight_training"])

    def test_state_counts_persistent_goals_and_experiences(self):
        goals = [
            {"id": "g1", "title": "goal", "status": "active"},
            {"id": "g2", "title": "done", "status": "completed"},
        ]
        experiences = [{"id": "e1", "event_type": "correction", "summary": "fixed"}]
        state = build_consciousness_state("user:1", goals, experiences)
        self.assertEqual(state["counts"]["active_goals"], 1)
        self.assertEqual(state["counts"]["recent_experiences"], 1)
        self.assertEqual(state["counts"]["forecast_evaluations"], 0)
        self.assertEqual(state["active_goals"][0]["id"], "g1")

    def test_owners_are_isolated(self):
        self.assertEqual(_owner_id({"type": "user", "user_id": "abc"}), "user:abc")
        self.assertEqual(_owner_id({"type": "service"}), "service-token-owner")


class ConsciousnessPersistenceCrudTests(unittest.TestCase):
    def setUp(self):
        import sqlite3
        from unittest.mock import patch
        from backend.app.consciousness_core import init_consciousness_db
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        init_consciousness_db(lambda: self.db)
        self.connect_patch = patch("backend.app.consciousness_core.connect", return_value=self.db)
        self.connect_patch.start()
    def tearDown(self):
        self.connect_patch.stop()
        self.db.close()
    def test_goal_lifecycle_and_experience_journal_persist(self):
        from backend.app.consciousness_core import GoalIn, GoalUpdateIn, ExperienceIn, create_goal, update_goal, add_experience, consciousness_state
        principal = {"type": "user", "user_id": "owner-a"}
        goal = create_goal(GoalIn(title="Улучшить проверку гипотез", priority=5), principal)
        self.assertTrue(goal["created"])
        self.assertEqual(goal["status"], "active")
        update = update_goal(goal["id"], GoalUpdateIn(status="completed"), principal)
        self.assertEqual(update["status"], "completed")
        experience = add_experience(ExperienceIn(session_id="a" * 32, event_type="correction", summary="Исправлена проверка граничного случая", outcome="Повторный тест пройден"), principal)
        self.assertTrue(experience["recorded"])
        state = consciousness_state(principal)
        self.assertEqual(state["counts"]["active_goals"], 0)
        self.assertEqual(state["counts"]["recent_experiences"], 1)
        self.assertEqual(state["recent_experiences"][0]["event_type"], "correction")
    def test_concurrent_goal_creation_cannot_exceed_owner_limit(self):
        from fastapi import HTTPException
        from backend.app import db as db_module
        from backend.app import consciousness_core
        from backend.app.consciousness_core import GoalIn, create_goal

        self.connect_patch.stop()
        with tempfile.TemporaryDirectory() as directory:
            database_path = os.path.join(directory, "goals.sqlite3")
            with patch.object(db_module, "DB_PATH", database_path):
                consciousness_core.init_consciousness_db()
                barrier = Barrier(2)
                principal = {"type": "user", "user_id": "concurrent-owner"}

                def create(title):
                    barrier.wait()
                    try:
                        return create_goal(GoalIn(title=title), principal)
                    except HTTPException as exc:
                        return exc.status_code

                with patch.object(consciousness_core, "MAX_ACTIVE_GOALS", 1):
                    with ThreadPoolExecutor(max_workers=2) as executor:
                        results = list(executor.map(create, ["Goal A", "Goal B"]))

                self.assertEqual(sum(isinstance(item, dict) for item in results), 1)
                self.assertEqual(results.count(409), 1)
                with db_module.connect() as db:
                    count = db.execute(
                        "SELECT COUNT(*) FROM versal_consciousness_goals "
                        "WHERE owner_id = ? AND status = 'active'",
                        ("user:concurrent-owner",),
                    ).fetchone()[0]
                self.assertEqual(count, 1)
        self.connect_patch.start()

    def test_reactivating_goal_cannot_exceed_active_goal_limit(self):
        from fastapi import HTTPException
        from backend.app import consciousness_core
        from backend.app.consciousness_core import GoalIn, GoalUpdateIn, create_goal, update_goal

        principal = {"type": "user", "user_id": "reactivation-owner"}
        active = create_goal(GoalIn(title="Active goal"), principal)
        paused = create_goal(GoalIn(title="Paused goal"), principal)
        update_goal(paused["id"], GoalUpdateIn(status="paused"), principal)

        with patch.object(consciousness_core, "MAX_ACTIVE_GOALS", 1):
            with self.assertRaises(HTTPException) as raised:
                update_goal(paused["id"], GoalUpdateIn(status="active"), principal)
        self.assertEqual(raised.exception.status_code, 409)
        goals = consciousness_core.list_goals(principal)["goals"]
        self.assertEqual(sum(item["status"] == "active" for item in goals), 1)
        self.assertEqual(next(item for item in goals if item["id"] == paused["id"])["status"], "paused")
        self.assertEqual(next(item for item in goals if item["id"] == active["id"])["status"], "active")

    def test_sensitive_data_is_redacted_before_analysis(self):
        from backend.app.consciousness_core import _redact_sensitive_text
        value = "email user@example.com Bearer abcdefghijklmnop password=hunter2 phone +1 202 555 0199"
        redacted = _redact_sensitive_text(value)
        self.assertNotIn("user@example.com", redacted)
        self.assertNotIn("abcdefghijklmnop", redacted)
        self.assertNotIn("hunter2", redacted)
        self.assertNotIn("202 555 0199", redacted)

    def test_goal_progress_and_next_step_are_persisted(self):
        from backend.app.consciousness_core import GoalIn, GoalUpdateIn, create_goal, update_goal, list_goals
        principal = {"type": "user", "user_id": "progress-owner"}
        goal = create_goal(GoalIn(title="Построить цикл самоанализа"), principal)
        updated = update_goal(goal["id"], GoalUpdateIn(progress=65, next_step="Проверить регрессионные тесты"), principal)
        self.assertEqual(updated["progress"], 65)
        self.assertEqual(updated["next_step"], "Проверить регрессионные тесты")
        stored = list_goals(principal)["goals"][0]
        self.assertEqual(stored["progress"], 65)

    def test_forecast_calibration_report_uses_resolved_outcomes_and_owner_scope(self):
        from backend.app.consciousness_core import forecast_calibration_report, _summarize_forecast_evaluations
        principal = {"type": "user", "user_id": "calibration-owner"}
        outcomes = ["matched", "partially_matched", "not_matched", "inconclusive", "matched", "matched"]
        for index, outcome in enumerate(outcomes):
            forecast_id = f"f-cal-{index}"
            self.db.execute(
                "INSERT INTO versal_consciousness_forecasts(id, owner_id, scenario, horizon, forecast_json) VALUES (?, ?, ?, ?, ?)",
                (forecast_id, "user:calibration-owner", "Scenario", "short", "{}"),
            )
            self.db.execute(
                "INSERT INTO versal_consciousness_forecast_evaluations(id, owner_id, forecast_id, outcome_status, observed_outcome) VALUES (?, ?, ?, ?, ?)",
                (f"e-{index}", "user:calibration-owner", forecast_id, outcome, "Observed"),
            )
        # Another owner's records must not affect this report.
        self.db.execute(
            "INSERT INTO versal_consciousness_forecasts(id, owner_id, scenario, horizon, forecast_json) VALUES (?, ?, ?, ?, ?)",
            ("f-other", "user:other", "Other", "long", "{}"),
        )
        self.db.execute(
            "INSERT INTO versal_consciousness_forecast_evaluations(id, owner_id, forecast_id, outcome_status, observed_outcome) VALUES (?, ?, ?, ?, ?)",
            ("e-other", "user:other", "f-other", "matched", "Observed"),
        )
        report = forecast_calibration_report(principal)
        overall = report["overall"]
        self.assertEqual(overall["evaluation_count"], 6)
        self.assertEqual(overall["unique_forecast_count"], 6)
        self.assertEqual(overall["repeated_evaluation_count"], 0)
        self.assertEqual(overall["resolved_count"], 5)
        self.assertEqual(overall["inconclusive_count"], 1)
        self.assertEqual(overall["owner_assessed_alignment"], 0.7)
        self.assertEqual(overall["sample_quality"], "descriptive")
        self.assertEqual(report["by_horizon"]["short"]["evaluation_count"], 6)
        self.assertFalse(report["independently_verified"])
        self.assertFalse(report["model_weights_changed"])

    def test_repeated_evaluations_cannot_fake_minimum_forecast_sample(self):
        from backend.app.consciousness_core import _summarize_forecast_evaluations
        rows = [{"forecast_id": "same-forecast", "outcome_status": "matched"} for _ in range(8)]
        report = _summarize_forecast_evaluations(rows)
        self.assertEqual(report["evaluation_count"], 8)
        self.assertEqual(report["unique_forecast_count"], 1)
        self.assertEqual(report["repeated_evaluation_count"], 7)
        self.assertEqual(report["sample_quality"], "insufficient")
        self.assertIsNone(report["owner_assessed_alignment"])

    def test_repeated_assessments_do_not_overweight_latest_forecast_outcome(self):
        from backend.app.consciousness_core import _summarize_forecast_evaluations
        rows = [
            {"forecast_id": "f1", "outcome_status": "matched"},
            {"forecast_id": "f1", "outcome_status": "not_matched"},
            {"forecast_id": "f2", "outcome_status": "matched"},
            {"forecast_id": "f3", "outcome_status": "matched"},
            {"forecast_id": "f4", "outcome_status": "not_matched"},
            {"forecast_id": "f5", "outcome_status": "matched"},
            {"forecast_id": "f6", "outcome_status": "not_matched"},
        ]
        report = _summarize_forecast_evaluations(rows)
        self.assertEqual(report["evaluation_count"], 7)
        self.assertEqual(report["unique_forecast_count"], 6)
        self.assertEqual(report["repeated_evaluation_count"], 1)
        self.assertEqual(report["outcome_counts"]["matched"], 3)
        self.assertEqual(report["outcome_counts"]["not_matched"], 3)
        self.assertEqual(report["owner_assessed_alignment"], 0.5)
        self.assertTrue(report["latest_evaluation_per_forecast"])

    def test_forecast_calibration_report_marks_small_samples_insufficient(self):
        from backend.app.consciousness_core import _summarize_forecast_evaluations
        for resolved_count in range(5):
            rows = ([{"outcome_status": "matched"}] * resolved_count
                    + [{"outcome_status": "inconclusive"}])
            with self.subTest(resolved_count=resolved_count):
                report = _summarize_forecast_evaluations(rows)
                self.assertEqual(report["resolved_count"], resolved_count)
                self.assertEqual(report["sample_quality"], "insufficient")
                self.assertIsNone(report["owner_assessed_alignment"])

        boundary = _summarize_forecast_evaluations(
            [{"outcome_status": "matched"}] * 5
        )
        self.assertEqual(boundary["resolved_count"], 5)
        self.assertEqual(boundary["sample_quality"], "descriptive")
        self.assertEqual(boundary["owner_assessed_alignment"], 1.0)

    def test_forecast_can_link_to_owner_scoped_causal_hypothesis(self):
        from unittest.mock import patch
        from fastapi import HTTPException
        from backend.app.consciousness_core import ForecastHypothesisLinkIn, link_forecast_to_causal_hypothesis, list_forecast_causal_hypotheses
        from backend.app.world_model import init_world_model_db
        principal = {"type": "user", "user_id": "link-owner"}
        self.db.execute("INSERT INTO versal_consciousness_forecasts(id, owner_id, scenario, horizon, forecast_json) VALUES (?, ?, ?, ?, ?)", ("forecast-a", "user:link-owner", "Проверка сценария", "short", "{}"))
        with patch("backend.app.world_model.connect", return_value=self.db):
            init_world_model_db()
        self.db.execute("INSERT INTO world_relations(session_id, source_id, target_id, relation_type, evidence, confidence) VALUES (?, ?, ?, ?, ?, ?)", ("session-a", "event-a", "event-b", "causes", "hypothesis", 0.6))
        relation_id = self.db.execute("SELECT id FROM world_relations").fetchone()["id"]
        payload = ForecastHypothesisLinkIn(session_id="session-a")
        first = link_forecast_to_causal_hypothesis("forecast-a", relation_id, payload, principal)
        second = link_forecast_to_causal_hypothesis("forecast-a", relation_id, payload, principal)
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        linked = list_forecast_causal_hypotheses("forecast-a", principal)
        self.assertEqual(linked["count"], 1)
        self.assertEqual(linked["items"][0]["relation_type"], "causes")
        self.assertFalse(linked["items"][0]["causation_verified"])
        with self.assertRaises(HTTPException) as error:
            list_forecast_causal_hypotheses("forecast-a", {"type": "user", "user_id": "other-owner"})
        self.assertEqual(error.exception.status_code, 404)

    def test_forecast_link_rejects_non_causal_and_wrong_session(self):
        from unittest.mock import patch
        from fastapi import HTTPException
        from backend.app.consciousness_core import ForecastHypothesisLinkIn, link_forecast_to_causal_hypothesis
        from backend.app.world_model import init_world_model_db
        principal = {"type": "user", "user_id": "link-owner"}
        self.db.execute("INSERT INTO versal_consciousness_forecasts(id, owner_id, scenario, horizon, forecast_json) VALUES (?, ?, ?, ?, ?)", ("forecast-a", "user:link-owner", "Проверка сценария", "short", "{}"))
        with patch("backend.app.world_model.connect", return_value=self.db):
            init_world_model_db()
        self.db.execute("INSERT INTO world_relations(session_id, source_id, target_id, relation_type, evidence, confidence) VALUES (?, ?, ?, ?, ?, ?)", ("session-a", "event-a", "event-b", "related_to", "hypothesis", 0.6))
        relation_id = self.db.execute("SELECT id FROM world_relations").fetchone()["id"]
        self.db.commit()
        with self.assertRaises(HTTPException) as wrong_session:
            link_forecast_to_causal_hypothesis("forecast-a", relation_id, ForecastHypothesisLinkIn(session_id="other"), principal)
        self.assertEqual(wrong_session.exception.status_code, 404)
        with self.assertRaises(HTTPException) as not_causal:
            link_forecast_to_causal_hypothesis("forecast-a", relation_id, ForecastHypothesisLinkIn(session_id="session-a"), principal)
        self.assertEqual(not_causal.exception.status_code, 422)

    def test_self_analysis_and_forecast_are_owner_scoped_and_persisted(self):
        import json
        from types import SimpleNamespace
        from unittest.mock import patch
        from backend.app.consciousness_core import (
            AnalysisIn, ForecastIn, ExperienceIn, add_experience,
            analyze_experience, forecast_scenario, list_analyses, list_forecasts,
        )
        principal = {"type": "user", "user_id": "analysis-owner"}
        add_experience(ExperienceIn(
            session_id="s" * 32, event_type="correction",
            summary="Исправлена ошибка обработки пустого ответа",
            outcome="Повторная проверка прошла",
        ), principal)
        class FakeResponses:
            def create(self, **kwargs):
                if "метакогнитивный аудит" in kwargs["input"].lower():
                    source = json.loads(kwargs["input"].rsplit("\n", 1)[-1])
                    evaluation_ids = [item["record_id"] for item in source.get("forecast_evaluations", [])]
                    return SimpleNamespace(output_text=json.dumps({
                        "summary": "Найдена подтверждённая коррекция.",
                        "strengths": ["Повторная проверка результата"],
                        "failure_patterns": [],
                        "lessons": ["Проверять пустые ответы"],
                        "next_actions": ["Добавить граничный тест"],
                        "evidence_assessment": {
                            "confidence": "medium",
                            "supported_claims": ["Проверка пустого ответа исправлена"],
                            "evidence_gaps": ["Нет длительного мониторинга"],
                            "contradictions": [],
                            "basis": "Одна запись опыта и оценка прогноза",
                        },
                        "forecast_learning": [{
                            "pattern": "Ранний сигнал нагрузки подтвердился",
                            "adjustment": "Отслеживать задержку отдельно",
                            "confidence": "medium",
                            "evidence_record_ids": evaluation_ids,
                        }],
                        "self_model_proposals": [{
                            "area": "Проверка границ",
                            "current_limit": "Не все пустые ответы покрыты",
                            "proposed_change": "Добавить тест",
                            "verification": "Повторить набор тестов",
                        }],
                        "verification_plan": ["Запустить граничные тесты"],
                    }))
                return SimpleNamespace(output_text=json.dumps({
                    "summary": "Сценарная оценка",
                    "outcomes": [{"title": "Задержка", "likelihood": "medium",
                                  "impact": "Сдвиг срока", "signals": ["Рост очереди"],
                                  "mitigation": "Снизить объём"}],
                    "assumptions": ["Ресурсы доступны"],
                    "unknowns": ["Фактическая нагрузка"],
                }))
        fake_client = SimpleNamespace(responses=FakeResponses())
        with patch("backend.app.consciousness_core.client", fake_client):
            forecast = forecast_scenario(ForecastIn(scenario="Что произойдёт, если объём задач вырастет вдвое?"), principal)
            from backend.app.consciousness_core import ForecastEvaluationIn, evaluate_forecast
            evaluate_forecast(forecast["id"], ForecastEvaluationIn(
                outcome_status="partially_matched",
                observed_outcome="Очередь выросла, задержка оказалась ниже прогноза.",
            ), principal)
            analysis = analyze_experience(AnalysisIn(), principal)
        self.assertTrue(analysis["stored"])
        self.assertEqual(analysis["report"]["evidence_count"], 1)
        self.assertEqual(analysis["report"]["audit_version"], "3.0")
        self.assertEqual(analysis["report"]["evidence_assessment"]["confidence"], "medium")
        self.assertEqual(analysis["report"]["self_model_proposals"][0]["approval_required"], True)
        self.assertFalse(analysis["report"]["self_model_proposals"][0]["applied"])
        self.assertEqual(analysis["report"]["verification_plan"], ["Запустить граничные тесты"])
        self.assertEqual(analysis["report"]["forecast_evaluation_count"], 1)
        self.assertEqual(len(analysis["report"]["forecast_learning"]), 1)
        self.assertEqual(analysis["report"]["forecast_learning"][0]["evidence_record_ids"], [
            "forecast_evaluation:" + list_forecasts(principal)["items"][0]["evaluations"][0]["id"]
        ])
        self.assertTrue(forecast["forecast"]["not_a_guarantee"])
        self.assertEqual(forecast["forecast"]["outcomes"][0]["likelihood"], "medium")
        self.assertEqual(len(list_analyses(principal)["items"]), 1)
        self.assertEqual(len(list_forecasts(principal)["items"]), 1)
        other = {"type": "user", "user_id": "other-owner"}
        self.assertEqual(list_analyses(other)["items"], [])
        self.assertEqual(list_forecasts(other)["items"], [])

    def test_goals_are_owner_scoped(self):
        from backend.app.consciousness_core import GoalIn, create_goal, list_goals, consciousness_state
        create_goal(GoalIn(title="Личная цель владельца A"), {"type": "user", "user_id": "owner-a"})
        self.assertEqual(list_goals({"type": "user", "user_id": "owner-b"})["goals"], [])
        self.assertEqual(consciousness_state({"type": "user", "user_id": "owner-b"})["counts"]["active_goals"], 0)





    def test_forecast_evaluation_is_owner_scoped_append_only_and_visible(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from fastapi import HTTPException
        from backend.app.consciousness_core import (
            ForecastIn, ForecastEvaluationIn, forecast_scenario,
            evaluate_forecast, list_forecasts, consciousness_state,
        )
        class FakeResponses:
            def create(self, **kwargs):
                return SimpleNamespace(output_text='{"summary":"Оценка","outcomes":[],"assumptions":[],"unknowns":[]}')
        owner = {"type": "user", "user_id": "forecast-owner"}
        other = {"type": "user", "user_id": "forecast-other"}
        with patch("backend.app.consciousness_core.client", SimpleNamespace(responses=FakeResponses())):
            forecast = forecast_scenario(
                ForecastIn(scenario="Что произойдёт при увеличении нагрузки?"), owner
            )
        first = evaluate_forecast(forecast["id"], ForecastEvaluationIn(
            outcome_status="partially_matched",
            observed_outcome="Очередь выросла, но задержка оказалась меньше ожидаемой; email owner@example.com.",
            evidence_note="Сравнение с фактическими метриками.",
        ), owner)
        second = evaluate_forecast(forecast["id"], ForecastEvaluationIn(
            outcome_status="matched",
            observed_outcome="Ранний сигнал роста очереди подтвердился.",
        ), owner)
        self.assertTrue(first["append_only"])
        self.assertFalse(first["independently_verified"])
        self.assertNotEqual(first["id"], second["id"])
        stored = list_forecasts(owner)["items"][0]
        self.assertEqual(stored["evaluation_count"], 2)
        self.assertNotIn("owner@example.com", str(stored["evaluations"]))
        state = consciousness_state(owner)
        self.assertEqual(state["counts"]["forecast_evaluations"], 2)
        self.assertNotIn("owner@example.com", str(state["recent_forecast_evaluations"]))
        self.assertEqual(
            {item["outcome_status"] for item in stored["evaluations"]},
            {"partially_matched", "matched"},
        )
        self.assertEqual(list_forecasts(other)["items"], [])
        with self.assertRaises(HTTPException) as error:
            evaluate_forecast(forecast["id"], ForecastEvaluationIn(
                outcome_status="inconclusive", observed_outcome="Нет данных."
            ), other)
        self.assertEqual(error.exception.status_code, 404)

    def test_forecast_learning_only_links_real_owner_evaluations(self):
        from backend.app.consciousness_core import _normalize_forecast_learning
        result = _normalize_forecast_learning({
            "forecast_learning": [{
                "pattern": "Сигнал очереди был полезен",
                "adjustment": "Проверять задержку отдельно",
                "confidence": "high",
                "evidence_record_ids": ["forecast_evaluation:1", "forged"],
            }]
        }, {"forecast_evaluation:1"})
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["evidence_record_ids"], ["forecast_evaluation:1"])
        self.assertEqual(result[0]["confidence"], "high")
        self.assertEqual(_normalize_forecast_learning({
            "forecast_learning": [{"pattern": "Без источника", "evidence_record_ids": ["forged"]}]
        }, {"forecast_evaluation:1"}), [])

    def test_forecast_evaluation_route_is_registered(self):
        from backend.app.consciousness_core import router, evaluate_forecast
        routes = [
            route for route in router.routes
            if getattr(route, "path", None) == "/v1/consciousness/forecasts/{forecast_id}/evaluate"
            and "POST" in (getattr(route, "methods", set()) or set())
        ]
        self.assertEqual(len(routes), 1)
        self.assertIs(routes[0].endpoint, evaluate_forecast)

    def test_goal_timeline_preserves_changes_and_is_owner_scoped(self):
        from backend.app.consciousness_core import (
            GoalIn, GoalUpdateIn, create_goal, update_goal, consciousness_timeline,
        )
        owner = {"type": "user", "user_id": "timeline-owner"}
        other = {"type": "user", "user_id": "timeline-other"}
        goal = create_goal(GoalIn(title="Развить устойчивую память"), owner)
        update_goal(goal["id"], GoalUpdateIn(progress=40, next_step="Добавить историю"), owner)
        update_goal(goal["id"], GoalUpdateIn(status="paused"), owner)
        own_timeline = consciousness_timeline(principal=owner)
        self.assertEqual(own_timeline["owner_scope"], "isolated")
        self.assertEqual(len(own_timeline["events"]), 3)
        self.assertEqual(own_timeline["events"][0]["kind"], "goal_updated")
        self.assertEqual(own_timeline["events"][0]["status"], "paused")
        self.assertIn("status", own_timeline["events"][0]["action"])
        self.assertEqual(consciousness_timeline(principal=other)["events"], [])
        self.assertFalse(own_timeline["inference_policy"]["interest_changes_auto_inferred"])

    def test_timeline_limit_is_bounded(self):
        from fastapi import HTTPException
        from backend.app.consciousness_core import consciousness_timeline
        with self.assertRaises(HTTPException):
            consciousness_timeline(limit=0, principal={"type": "user", "user_id": "limit-owner"})



    def test_goal_and_timeline_routes_are_registered(self):
        from backend.app.consciousness_core import router, create_goal, consciousness_timeline
        goal_routes = [
            route for route in router.routes
            if getattr(route, "path", None) == "/v1/consciousness/goals"
            and "POST" in (getattr(route, "methods", set()) or set())
        ]
        timeline_routes = [
            route for route in router.routes
            if getattr(route, "path", None) == "/v1/consciousness/timeline"
            and "GET" in (getattr(route, "methods", set()) or set())
        ]
        self.assertEqual(len(goal_routes), 1)
        self.assertIs(goal_routes[0].endpoint, create_goal)
        self.assertEqual(len(timeline_routes), 1)
        self.assertIs(timeline_routes[0].endpoint, consciousness_timeline)



    def test_longitudinal_interest_requires_three_records_and_thirty_days(self):
        from backend.app.consciousness_core import _normalize_longitudinal_analysis
        evidence_index = {f"r{i}": {"kind": "experience_observation", "date": date, "summary": "interest"}
                          for i, date in enumerate(("2026-01-01", "2026-01-20", "2026-02-05"), 1)}
        evidence_dates = {key: value["date"] for key, value in evidence_index.items()}
        report = {"interest_signals": [{
            "signal": "Повторяющийся интерес",
            "confidence": "high",
            "evidence_record_ids": ["r1", "r2", "r3", "forged"],
        }]}
        normalized = _normalize_longitudinal_analysis(report, evidence_index, evidence_dates, set(), {}, set())
        signal = normalized["interest_signals"][0]
        self.assertEqual(signal["classification"], "long_term_pattern")
        self.assertEqual(signal["evidence_record_ids"], ["r1", "r2", "r3"])
        self.assertEqual(signal["evidence_span_days"], 35)

    def test_single_or_short_span_interest_is_not_long_term(self):
        from backend.app.consciousness_core import _normalize_longitudinal_analysis
        index = {
            "a": {"kind": "experience_observation", "date": "2026-01-01", "summary": "x"},
            "b": {"kind": "experience_observation", "date": "2026-01-02", "summary": "x"},
        }
        dates = {key: value["date"] for key, value in index.items()}
        result = _normalize_longitudinal_analysis(
            {"interest_signals": [{"signal": "Единичная тема", "confidence": "high", "evidence_record_ids": ["a", "unknown"]}]},
            index, dates, set(), {}, set(),
        )
        self.assertEqual(result["interest_signals"][0]["classification"], "single_occurrence")
        self.assertEqual(result["interest_signals"][0]["confidence"], "low")
        repeated = _normalize_longitudinal_analysis(
            {"interest_signals": [{"signal": "Повтор", "evidence_record_ids": ["a", "b"]}]},
            index, dates, set(), {}, set(),
        )
        self.assertEqual(repeated["interest_signals"][0]["classification"], "repeated")

    def test_goal_evolution_and_correction_patterns_require_matching_evidence(self):
        from backend.app.consciousness_core import _normalize_longitudinal_analysis
        index = {"g1": {"kind": "goal_created"}, "g2": {"kind": "goal_updated"},
                 "c1": {"kind": "experience_correction"}}
        normalized = _normalize_longitudinal_analysis(
            {
                "goal_evolution": [{"goal_id": "goal-a", "goal_title": "Цель",
                                   "change_summary": "Прогресс", "trajectory": "advancing",
                                   "confidence": "high", "evidence_record_ids": ["g1", "g2", "c1"]}],
                "correction_patterns": [{"pattern": "Повтор ошибки", "prevention": "Добавить тест",
                                         "confidence": "high", "evidence_record_ids": ["c1", "g1"]}],
            },
            index, {}, {"goal-a"}, {"g1": "goal-a", "g2": "goal-a"}, {"c1"},
        )
        self.assertEqual(normalized["goal_evolution"][0]["evidence_record_ids"], ["g1", "g2"])
        self.assertEqual(normalized["correction_patterns"][0]["evidence_record_ids"], ["c1"])


if __name__ == "__main__":
    unittest.main()
