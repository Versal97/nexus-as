import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app import open_ended_intelligence as engine


class OpenEndedIntelligenceTests(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        self.patch_connect = patch.object(engine, "connect", self.connect)
        self.patch_connect.start()
        engine.init_open_ended_db()

    def tearDown(self):
        self.patch_connect.stop()
        os.unlink(self.path)

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def test_nested_router_exposes_expected_public_api_paths(self):
        from fastapi import FastAPI
        from backend.app.advanced_intelligence import router as intelligence_router
        app = FastAPI()
        app.include_router(intelligence_router)
        paths = set(app.openapi()["paths"])
        self.assertIn("/v1/intelligence/open-ended/status", paths)
        self.assertIn("/v1/intelligence/open-ended/progress", paths)
        self.assertIn("/v1/intelligence/open-ended/improvement-plan", paths)
        self.assertIn("/v1/intelligence/open-ended/next-experiment", paths)
        self.assertIn("/v1/intelligence/open-ended/schedule-next-cycle", paths)
        self.assertIn("/v1/intelligence/open-ended/diagnostics", paths)
        self.assertIn("/v1/intelligence/open-ended/next-hypothesis", paths)
        self.assertIn("/v1/intelligence/open-ended/hypotheses/record", paths)
        self.assertIn("/v1/intelligence/open-ended/hypotheses/history", paths)
        self.assertIn("/v1/intelligence/open-ended/hypotheses/{hypothesis_id}/decision", paths)
        self.assertIn("/v1/intelligence/open-ended/evaluate-candidate", paths)
        self.assertIn("/v1/intelligence/open-ended/candidate-evaluations", paths)
        self.assertIn("/v1/intelligence/open-ended/cycle", paths)
        self.assertIn("/v1/intelligence/open-ended/cycle/{cycle_id}/results", paths)
        self.assertIn("/v1/intelligence/open-ended/history", paths)

    def test_status_is_honest_about_unproven_unbounded_intelligence(self):
        status = engine.build_open_ended_status("test")
        self.assertIsNone(status["fixed_total_cycle_limit"])
        self.assertFalse(status["claims"]["general_intelligence_proven"])
        self.assertFalse(status["claims"]["unbounded_intelligence_proven"])
        self.assertEqual(status["autonomy"]["provider_calls"], 0)

    def test_cycles_repeat_without_a_fixed_total_count(self):
        first = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="test"))
        second = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(
            session_id="test", objective="Новая цель", observed_gaps=["перенос между доменами"]
        ))
        self.assertEqual(first["cycle_number"], 1)
        self.assertEqual(second["cycle_number"], 2)
        self.assertEqual(first["frontier_size"], len(engine.DIMENSIONS))
        self.assertNotEqual(
            first["frontier"][0]["dimension"], second["frontier"][0]["dimension"]
        )
        self.assertEqual(second["frontier_size"], len(engine.DIMENSIONS) + 1)
        self.assertEqual(second["frontier"][-1]["dimension"], "emergent_gap")
        self.assertFalse(second["code_executed"])
        self.assertFalse(second["production_changed"])

    def test_concurrent_cycle_creation_allocates_unique_sequential_numbers(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        count = 8
        barrier = Barrier(count)

        def create(index):
            barrier.wait()
            return engine.create_open_ended_cycle(
                engine.OpenEndedCycleIn(
                    session_id="parallel-cycle-owner",
                    objective=f"Параллельная цель {index}",
                )
            )

        with ThreadPoolExecutor(max_workers=count) as executor:
            cycles = list(executor.map(create, range(count)))

        numbers = sorted(item["cycle_number"] for item in cycles)
        self.assertEqual(numbers, list(range(1, count + 1)))
        with self.connect() as db:
            persisted = db.execute(
                "SELECT COUNT(*), COUNT(DISTINCT cycle_number), "
                "MIN(cycle_number), MAX(cycle_number) "
                "FROM open_ended_intelligence_cycles WHERE session_id = ?",
                ("parallel-cycle-owner",),
            ).fetchone()
        self.assertEqual(persisted[0], count)
        self.assertEqual(persisted[1], count)
        self.assertEqual(persisted[2], 1)
        self.assertEqual(persisted[3], count)

    def test_progress_report_tracks_measured_improvement_and_session_isolation(self):
        scores = [0.2, 0.35, 0.7, 0.85]
        for score in scores:
            cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="progress-owner"))
            task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="progress-owner", results=[{
                    "task_id": task["task_id"],
                    "passed": score >= 0.5,
                    "score": score,
                    "evidence": "Повторяемый контрольный набор",
                }]),
            )
        progress = engine.build_open_ended_progress("progress-owner")
        reasoning = progress["dimensions"]["reasoning"]
        self.assertEqual(reasoning["scored_count"], 4)
        self.assertEqual(reasoning["trend"], "improving")
        self.assertAlmostEqual(reasoning["mean_score"], 0.525)
        self.assertIn("reasoning", progress["improving_dimensions"])
        isolated = engine.build_open_ended_progress("other-session")
        self.assertEqual(isolated["benchmark_results_count"], 0)
        self.assertEqual(isolated["overall_mean_score"], None)

    def test_improvement_plan_flags_weak_dimensions_and_requires_holdout(self):
        for score in [0.2, 0.25, 0.3, 0.35]:
            cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="plan-owner"))
            task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="plan-owner", results=[{
                    "task_id": task["task_id"],
                    "passed": score >= 0.5,
                    "score": score,
                    "evidence": "Повторяемый baseline",
                }]),
            )
        plan = engine.build_open_ended_improvement_plan("plan-owner")
        reasoning = next(item for item in plan["plans"] if item["dimension"] == "reasoning")
        self.assertEqual(reasoning["status"], "weakness_detected")
        self.assertIn("low_mean_score", reasoning["signals"])
        self.assertTrue(reasoning["acceptance_criteria"]["require_independent_holdout"])
        self.assertFalse(reasoning["execution"]["tests_executed"])
        self.assertFalse(reasoning["execution"]["production_changed"])
        self.assertFalse(plan["automatic_execution"])

    def test_improvement_plan_prioritizes_measured_regression(self):
        for score in [0.9, 0.85, 0.8, 0.2]:
            cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="regression-plan"))
            task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="regression-plan", results=[{
                    "task_id": task["task_id"],
                    "passed": score >= 0.5,
                    "score": score,
                    "evidence": "Независимый контрольный результат",
                }]),
            )
        plan = engine.build_open_ended_improvement_plan("regression-plan")
        reasoning = next(item for item in plan["plans"] if item["dimension"] == "reasoning")
        self.assertEqual(reasoning["status"], "weakness_detected")
        self.assertEqual(reasoning["priority"], "high")
        self.assertIn("measured_regression", reasoning["signals"])

    def test_improvement_plan_marks_missing_data_without_claiming_weakness(self):
        plan = engine.build_open_ended_improvement_plan("empty-plan-session")
        self.assertEqual(plan["plan_count"], len(engine.DIMENSIONS))
        self.assertTrue(all(item["status"] == "no_evidence" for item in plan["plans"]))
        self.assertTrue(all(not item["signals"] for item in plan["plans"]))

    def test_next_experiment_prefers_regressing_dimension_and_is_session_scoped(self):
        for score in [0.9, 0.85, 0.8, 0.2]:
            cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="scheduler-a"))
            task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="scheduler-a", results=[{
                    "task_id": task["task_id"], "passed": score >= 0.5,
                    "score": score, "evidence": "Повторяемый тест scheduler",
                }]),
            )
        recommendation = engine.build_next_experiment_recommendation("scheduler-a")
        self.assertEqual(recommendation["recommendation"]["dimension"], "reasoning")
        self.assertEqual(recommendation["recommendation"]["reason"], "measured_regression")
        self.assertFalse(recommendation["automatic_execution"])
        other = engine.build_next_experiment_recommendation("scheduler-b")
        self.assertNotEqual(other["session_id"], recommendation["session_id"])

    def test_next_experiment_collects_evidence_when_no_scores_exist(self):
        recommendation = engine.build_next_experiment_recommendation("scheduler-empty")
        self.assertEqual(recommendation["recommendation"]["reason"], "collect_more_evidence")
        self.assertEqual(recommendation["recommendation"]["observed_metrics"]["scored_count"], 0)

    def test_schedule_next_cycle_creates_cycle_without_running_tests(self):
        response = engine.schedule_next_open_ended_cycle("scheduler-cycle")
        self.assertEqual(response["status"], "cycle_scheduled")
        self.assertEqual(response["cycle"]["cycle_number"], 1)
        self.assertEqual(response["cycle"]["frontier_size"], len(engine.DIMENSIONS) + 1)
        self.assertFalse(response["tests_executed"])
        self.assertFalse(response["automatic_approval"])
        self.assertFalse(response["production_changed"])

    def test_candidate_evaluation_requires_independent_holdout_and_human_review(self):
        def items(prefix, scores):
            return [
                {"task_id": f"{prefix}-{index}", "passed": score >= 0.5,
                 "score": score, "evidence": "Повторяемый контрольный отчёт"}
                for index, score in enumerate(scores)
            ]

        report = engine.build_candidate_evaluation(engine.CandidateEvaluationIn(
            session_id="candidate-review",
            dimension="reasoning",
            baseline=items("dev", [0.4, 0.45, 0.5, 0.45]),
            candidate=items("dev", [0.55, 0.6, 0.65, 0.6]),
            holdout_baseline=items("hold", [0.4, 0.45, 0.5, 0.45]),
            holdout_candidate=items("hold", [0.55, 0.6, 0.65, 0.6]),
        ))
        self.assertEqual(report["decision"], "eligible_for_human_review")
        self.assertAlmostEqual(report["development"]["mean_score_gain"], 0.15)
        self.assertAlmostEqual(report["independent_holdout"]["mean_score_gain"], 0.15)
        self.assertFalse(report["execution"]["automatic_approval"])
        self.assertFalse(report["execution"]["production_changed"])

    def test_candidate_evaluation_rejects_holdout_regression(self):
        def items(prefix, scores):
            return [
                {"task_id": f"{prefix}-{index}", "passed": score >= 0.5,
                 "score": score, "evidence": "Независимый отчёт"}
                for index, score in enumerate(scores)
            ]

        report = engine.build_candidate_evaluation(engine.CandidateEvaluationIn(
            dimension="reasoning",
            baseline=items("dev", [0.4, 0.4, 0.4, 0.4]),
            candidate=items("dev", [0.6, 0.6, 0.6, 0.6]),
            holdout_baseline=items("hold", [0.7, 0.7, 0.7, 0.7]),
            holdout_candidate=items("hold", [0.4, 0.4, 0.4, 0.4]),
        ))
        self.assertEqual(report["decision"], "rejected")
        self.assertIn("independent_holdout_gain_below_threshold", report["reason_codes"])
        self.assertIn("holdout_pass_rate_regressed", report["reason_codes"])

    def test_candidate_evaluation_is_persisted_and_session_scoped(self):
        def items(prefix, scores):
            return [
                {"task_id": f"{prefix}-{index}", "passed": score >= 0.5,
                 "score": score, "evidence": "Проверяемый протокол"}
                for index, score in enumerate(scores)
            ]

        report = engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
            session_id="journal-owner",
            dimension="reasoning",
            baseline=items("dev", [0.4, 0.4, 0.4, 0.4]),
            candidate=items("dev", [0.6, 0.6, 0.6, 0.6]),
            holdout_baseline=items("hold", [0.4, 0.4, 0.4, 0.4]),
            holdout_candidate=items("hold", [0.6, 0.6, 0.6, 0.6]),
        ))
        self.assertTrue(report["evaluation_id"])
        self.assertTrue(report["created_at"])
        history = engine.open_ended_candidate_evaluations("journal-owner", 10)
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["evaluation_id"], report["evaluation_id"])
        self.assertEqual(history["items"][0]["decision"], "eligible_for_human_review")
        self.assertEqual(engine.open_ended_candidate_evaluations("other-owner", 10)["count"], 0)
        self.assertFalse(history["automatic_approval"])

    def test_candidate_evaluation_history_obeys_limit(self):
        def items(prefix, scores):
            return [
                {"task_id": f"{prefix}-{index}", "passed": score >= 0.5,
                 "score": score, "evidence": "Контрольный протокол"}
                for index, score in enumerate(scores)
            ]

        for offset in range(3):
            scores = [0.4 + offset * 0.05] * 4
            engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
                session_id="journal-limit",
                dimension="reasoning",
                baseline=items(f"dev-{offset}", [0.3] * 4),
                candidate=items(f"dev-{offset}", scores),
                holdout_baseline=items(f"hold-{offset}", [0.3] * 4),
                holdout_candidate=items(f"hold-{offset}", scores),
            ))
        history = engine.open_ended_candidate_evaluations("journal-limit", 2)
        self.assertEqual(history["count"], 2)

    def test_candidate_evaluation_rejects_nan_and_infinite_scores(self):
        def items(prefix, score):
            return [
                {"task_id": f"{prefix}-{index}", "passed": True,
                 "score": score, "evidence": "Проверяемый протокол"}
                for index in range(4)
            ]

        for invalid_score in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(score=invalid_score):
                # Pydantic rejects these values at the request-model boundary,
                # before the evaluation function can be called.
                with self.assertRaises(ValidationError):
                    engine.CandidateEvaluationIn(
                        dimension="reasoning",
                        baseline=items("dev", 0.4),
                        candidate=items("dev", invalid_score),
                        holdout_baseline=items("hold", 0.4),
                        holdout_candidate=items("hold", 0.6),
                    )

    def test_candidate_evaluation_rejects_reused_holdout_task_ids(self):
        def items(prefix):
            return [
                {"task_id": f"{prefix}-{index}", "passed": True,
                 "score": 0.8, "evidence": "Контрольное свидетельство"}
                for index in range(4)
            ]

        with self.assertRaises(HTTPException) as error:
            engine.build_candidate_evaluation(engine.CandidateEvaluationIn(
                dimension="reasoning",
                baseline=items("dev"),
                candidate=items("dev"),
                holdout_baseline=items("dev"),
                holdout_candidate=items("dev"),
            ))
        self.assertEqual(error.exception.status_code, 400)

    def test_observed_gaps_normalize_tabs_newlines_and_repeated_whitespace(self):
        normalized = engine._clean_gap("  пробел\tмежду\nсловами   и   ещё  ")
        self.assertEqual(normalized, "пробел между словами и ещё")

    def test_benchmark_results_accept_only_tasks_from_same_session_cycle(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="owner-a"))
        task_id = cycle["frontier"][0]["task_id"]
        result = engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="owner-a", results=[{
                "task_id": task_id, "passed": True, "score": 0.9,
                "evidence": "Повторяемый тестовый отчёт"
            }])
        )
        self.assertEqual(result["passed"], 1)
        self.assertFalse(result["automatic_skill_unlock"])
        with self.assertRaises(HTTPException) as error:
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="owner-b", results=[{
                    "task_id": task_id, "passed": True
                }])
            )
        self.assertEqual(error.exception.status_code, 404)

    def test_concurrent_result_submissions_do_not_lose_other_tasks(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        cycle = engine.create_open_ended_cycle(
            engine.OpenEndedCycleIn(session_id="parallel-results-owner")
        )
        task_ids = [item["task_id"] for item in cycle["frontier"][:2]]
        barrier = Barrier(2)

        def record(task_id, score):
            barrier.wait()
            return engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(
                    session_id="parallel-results-owner",
                    results=[{
                        "task_id": task_id,
                        "passed": True,
                        "score": score,
                        "evidence": "Параллельное регрессионное доказательство",
                    }],
                ),
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(record, task_ids[0], 0.8),
                executor.submit(record, task_ids[1], 0.9),
            ]
            [future.result() for future in futures]

        with self.connect() as db:
            row = db.execute(
                "SELECT results_json FROM open_ended_intelligence_cycles "
                "WHERE id = ? AND session_id = ?",
                (cycle["cycle_id"], "parallel-results-owner"),
            ).fetchone()
        saved = {item["task_id"] for item in __import__("json").loads(row["results_json"])}
        self.assertEqual(saved, set(task_ids))

    def test_concurrent_hypothesis_decisions_are_immutable(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        hypothesis_id = "concurrent-hypothesis"
        with self.connect() as db:
            db.execute(
                "INSERT INTO open_ended_hypothesis_history "
                "(id, session_id, dimension, pattern, hypothesis_json, decision, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'pending', ?)",
                (
                    hypothesis_id,
                    "decision-owner",
                    "reasoning",
                    "test-pattern",
                    "{}",
                    "2026-12-20T00:00:00+00:00",
                ),
            )

        barrier = Barrier(2)

        def decide(decision, evidence):
            barrier.wait()
            try:
                return engine.decide_open_ended_hypothesis(
                    hypothesis_id,
                    engine.HypothesisDecisionIn(
                        session_id="decision-owner",
                        decision=decision,
                        evidence=evidence,
                    ),
                )["decision"]
            except HTTPException as exc:
                return exc.status_code

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(
                lambda item: decide(*item),
                [
                    ("inconclusive", "Недостаточно данных для вывода."),
                    ("rejected", "Проверка опровергла гипотезу."),
                ],
            ))

        self.assertEqual(sum(item in {"inconclusive", "rejected"} for item in results), 1)
        self.assertEqual(results.count(409), 1)
        with self.connect() as db:
            saved = db.execute(
                "SELECT decision, decision_evidence FROM open_ended_hypothesis_history "
                "WHERE id = ?",
                (hypothesis_id,),
            ).fetchone()
        self.assertIn(saved["decision"], {"inconclusive", "rejected"})
        self.assertTrue(saved["decision_evidence"])

    def test_unknown_or_duplicate_task_results_are_rejected(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="test"))
        with self.assertRaises(HTTPException) as unknown:
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="test", results=[{
                    "task_id": "not-a-real-task", "passed": True
                }])
            )
        self.assertEqual(unknown.exception.status_code, 400)
        task_id = cycle["frontier"][0]["task_id"]
        with self.assertRaises(HTTPException) as duplicate:
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="test", results=[
                    {"task_id": task_id, "passed": True},
                    {"task_id": task_id, "passed": False},
                ])
            )
        self.assertEqual(duplicate.exception.status_code, 400)

    def test_results_are_measured_locally_and_never_unlock_skills_automatically(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="test"))
        result = engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="test", results=[{
                "task_id": cycle["frontier"][0]["task_id"],
                "passed": False,
                "score": 0.2,
            }])
        )
        self.assertEqual(result["failed"], 1)
        self.assertEqual(result["score_scope"], "only submitted benchmark items; not a general-intelligence score")
        self.assertFalse(result["automatic_skill_unlock"])
        self.assertFalse(result["automatic_model_training"])


    def test_hypothesis_history_persists_human_decisions_and_is_session_scoped(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="hyp-owner"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="hyp-owner", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.1,
                "evidence": "Проверяемый сбой reasoning",
            }]),
        )
        saved = engine.record_open_ended_hypothesis("hyp-owner")
        self.assertEqual(saved["decision"], "pending")
        self.assertTrue(saved["hypothesis_id"])
        self.assertEqual(engine.list_open_ended_hypotheses("other-session")["count"], 0)

        def items(prefix, score):
            return [
                {"task_id": f"{prefix}-{index}", "passed": score >= 0.5,
                 "score": score, "evidence": "Повторная парная проверка гипотезы"}
                for index in range(4)
            ]

        evaluation = engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
            session_id="hyp-owner",
            dimension="reasoning",
            hypothesis_id=saved["hypothesis_id"],
            baseline=items("dev", 0.7),
            candidate=items("dev", 0.6),
            holdout_baseline=items("hold", 0.7),
            holdout_candidate=items("hold", 0.6),
        ))
        self.assertEqual(evaluation["decision"], "rejected")

        decision = engine.decide_open_ended_hypothesis(
            saved["hypothesis_id"],
            engine.HypothesisDecisionIn(
                session_id="hyp-owner",
                decision="rejected",
                evidence="Независимый holdout не подтвердил повторяемость гипотезы.",
            ),
        )
        self.assertEqual(decision["decision"], "rejected")
        self.assertFalse(decision["model_trained"])
        history = engine.list_open_ended_hypotheses("hyp-owner")
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["decision"], "rejected")
        with self.assertRaises(HTTPException) as duplicate:
            engine.decide_open_ended_hypothesis(
                saved["hypothesis_id"],
                engine.HypothesisDecisionIn(
                    session_id="hyp-owner", decision="supported",
                    evidence="Повторное решение не должно перезаписать первое.",
                ),
            )
        self.assertEqual(duplicate.exception.status_code, 409)

    def test_hypothesis_history_rejects_cross_session_access_and_invalid_decisions(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="hyp-private"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="hyp-private", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.1,
                "evidence": "Частное наблюдение",
            }]),
        )
        saved = engine.record_open_ended_hypothesis("hyp-private")
        with self.assertRaises(HTTPException) as private:
            engine.decide_open_ended_hypothesis(
                saved["hypothesis_id"],
                engine.HypothesisDecisionIn(
                    session_id="another-session", decision="supported",
                    evidence="Это решение из другой сессии и должно быть запрещено.",
                ),
            )
        self.assertEqual(private.exception.status_code, 404)
        with self.assertRaises(HTTPException) as invalid:
            engine.decide_open_ended_hypothesis(
                saved["hypothesis_id"],
                engine.HypothesisDecisionIn(
                    session_id="hyp-private", decision="guess",
                    evidence="Невалидное значение решения должно быть запрещено.",
                ),
            )
        self.assertEqual(invalid.exception.status_code, 400)

    def test_hypothesis_record_requires_evidence(self):
        with self.assertRaises(HTTPException) as error:
            engine.record_open_ended_hypothesis("hyp-empty")
        self.assertEqual(error.exception.status_code, 409)

    def test_diagnostics_detect_repeated_failures_and_score_pass_mismatch(self):
        for index, (passed, score) in enumerate([(False, 0.2), (False, 0.25), (True, 0.3)]):
            cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="diagnostics-owner"))
            task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
            engine.record_open_ended_results(
                cycle["cycle_id"],
                engine.OpenEndedResultsIn(session_id="diagnostics-owner", results=[{
                    "task_id": task["task_id"], "passed": passed, "score": score,
                    "evidence": f"Повторяемое свидетельство {index}",
                }]),
            )
        report = engine.build_open_ended_diagnostics("diagnostics-owner")
        reasoning = next(item for item in report["dimensions"] if item["dimension"] == "reasoning")
        pattern_types = [item["type"] for item in reasoning["patterns"]]
        self.assertIn("repeated_failures", pattern_types)
        self.assertIn("pass_score_mismatch", pattern_types)
        self.assertEqual(report["next_hypothesis"]["dimension"], "reasoning")
        self.assertEqual(report["next_hypothesis"]["pattern"], "repeated_failures")
        self.assertFalse(report["next_hypothesis"]["execution"]["production_changed"])

    def test_diagnostics_are_session_isolated_and_empty_data_is_not_a_failure(self):
        empty = engine.build_open_ended_diagnostics("diagnostics-empty")
        self.assertIsNone(empty["next_hypothesis"])
        self.assertEqual(empty["hypothesis_count"], 0)
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="diagnostics-private"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="diagnostics-private", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.1,
                "evidence": "Только в приватной сессии",
            }]),
        )
        self.assertIsNone(engine.build_open_ended_diagnostics("diagnostics-empty")["next_hypothesis"])
        private = engine.build_open_ended_diagnostics("diagnostics-private")
        transfer = next(item for item in private["dimensions"] if item["dimension"] == "transfer")
        self.assertEqual(transfer["observation_count"], 0)
        reasoning = next(item for item in private["dimensions"] if item["dimension"] == "reasoning")
        self.assertEqual(reasoning["failure_count"], 1)

    def test_next_hypothesis_is_deterministic_and_does_not_execute(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="hypothesis-deterministic"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="hypothesis-deterministic", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.2,
                "evidence": "Проверяемое свидетельство",
            }]),
        )
        first = engine.build_next_open_ended_hypothesis("hypothesis-deterministic")
        second = engine.build_next_open_ended_hypothesis("hypothesis-deterministic")
        self.assertEqual(first["hypothesis"], second["hypothesis"])
        self.assertEqual(first["hypothesis"]["pattern"], "low_scores")
        self.assertFalse(first["automatic_execution"])
        self.assertFalse(first["production_changed"])

    def test_diagnostics_identify_missing_evidence(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="missing-evidence"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "planning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="missing-evidence", results=[{
                "task_id": task["task_id"], "passed": True, "score": 0.8, "evidence": "",
            }]),
        )
        report = engine.build_open_ended_diagnostics("missing-evidence")
        planning = next(item for item in report["dimensions"] if item["dimension"] == "planning")
        self.assertEqual(planning["patterns"][0]["type"], "missing_evidence")


    def test_candidate_evaluation_links_to_hypothesis_and_gates_decision(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="linked-hypothesis"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="linked-hypothesis", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.2,
                "evidence": "Повторяемая ошибка для проверки гипотезы",
            }]),
        )
        hypothesis = engine.record_open_ended_hypothesis("linked-hypothesis")

        def items(prefix, scores):
            return [
                {"task_id": f"{prefix}-{i}", "passed": score >= 0.5,
                 "score": score, "evidence": "Парное независимое свидетельство"}
                for i, score in enumerate(scores)
            ]

        with self.assertRaises(HTTPException) as unlinked:
            engine.decide_open_ended_hypothesis(
                hypothesis["hypothesis_id"],
                engine.HypothesisDecisionIn(
                    session_id="linked-hypothesis", decision="supported",
                    evidence="Нельзя подтвердить без повторной оценки.",
                ),
            )
        self.assertEqual(unlinked.exception.status_code, 409)

        report = engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
            session_id="linked-hypothesis", dimension="reasoning",
            hypothesis_id=hypothesis["hypothesis_id"],
            baseline=items("dev", [0.4, 0.4, 0.4, 0.4]),
            candidate=items("dev", [0.6, 0.6, 0.6, 0.6]),
            holdout_baseline=items("hold", [0.4, 0.4, 0.4, 0.4]),
            holdout_candidate=items("hold", [0.6, 0.6, 0.6, 0.6]),
        ))
        self.assertEqual(report["hypothesis_id"], hypothesis["hypothesis_id"])
        self.assertEqual(report["decision"], "eligible_for_human_review")
        decision = engine.decide_open_ended_hypothesis(
            hypothesis["hypothesis_id"],
            engine.HypothesisDecisionIn(
                session_id="linked-hypothesis", decision="supported",
                evidence="Независимый holdout повторил улучшение на четырёх задачах.",
            ),
        )
        self.assertEqual(decision["decision"], "supported")
        self.assertFalse(decision["model_trained"])
        with self.assertRaises(HTTPException) as closed:
            engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
                session_id="linked-hypothesis", dimension="reasoning",
                hypothesis_id=hypothesis["hypothesis_id"],
                baseline=items("dev2", [0.4, 0.4, 0.4, 0.4]),
                candidate=items("dev2", [0.6, 0.6, 0.6, 0.6]),
                holdout_baseline=items("hold2", [0.4, 0.4, 0.4, 0.4]),
                holdout_candidate=items("hold2", [0.6, 0.6, 0.6, 0.6]),
            ))
        self.assertEqual(closed.exception.status_code, 409)

    def test_hypothesis_candidate_link_rejects_cross_session_and_wrong_dimension(self):
        cycle = engine.create_open_ended_cycle(engine.OpenEndedCycleIn(session_id="link-owner"))
        task = next(item for item in cycle["frontier"] if item["dimension"] == "reasoning")
        engine.record_open_ended_results(
            cycle["cycle_id"],
            engine.OpenEndedResultsIn(session_id="link-owner", results=[{
                "task_id": task["task_id"], "passed": False, "score": 0.1,
                "evidence": "Свидетельство для гипотезы",
            }]),
        )
        hypothesis = engine.record_open_ended_hypothesis("link-owner")
        def items(prefix):
            return [{"task_id": f"{prefix}-{i}", "passed": True, "score": 0.8,
                     "evidence": "Достаточное свидетельство"} for i in range(4)]
        with self.assertRaises(HTTPException) as private:
            engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
                session_id="other-owner", dimension="reasoning",
                hypothesis_id=hypothesis["hypothesis_id"],
                baseline=items("d"), candidate=items("d"),
                holdout_baseline=items("h"), holdout_candidate=items("h"),
            ))
        self.assertEqual(private.exception.status_code, 404)
        with self.assertRaises(HTTPException) as wrong_dimension:
            engine.evaluate_open_ended_candidate(engine.CandidateEvaluationIn(
                session_id="link-owner", dimension="transfer",
                hypothesis_id=hypothesis["hypothesis_id"],
                baseline=items("d"), candidate=items("d"),
                holdout_baseline=items("h"), holdout_candidate=items("h"),
            ))
        self.assertEqual(wrong_dimension.exception.status_code, 400)

if __name__ == "__main__":
    unittest.main()
