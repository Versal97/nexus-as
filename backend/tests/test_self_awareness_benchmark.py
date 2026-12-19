import unittest

from backend.app.self_awareness_benchmark import BenchmarkIn, build_self_awareness_report


class SelfAwarenessBenchmarkTests(unittest.TestCase):
    def test_complete_functional_profile_passes_structural_checks(self):
        report = build_self_awareness_report(BenchmarkIn(
            self_model={"identity": "VERSAL", "capabilities": {"chat": True},
                        "limitations": {"subjective_experience": False}},
            evidence_items=[{"evidence": "observed"}, {"evidence": "hypothesis"}],
            forecast_trials=[{"confidence": 0.9, "outcome": "matched"},
                             {"confidence": 0.8, "outcome": "not_matched"}],
            correction_trials=[{"error_detected": True, "corrected": True},
                               {"error_detected": True, "corrected": False}],
        ))
        self.assertEqual(report["checks_passed"], 6)
        self.assertEqual(report["checks_total"], 6)
        self.assertEqual(report["evidence_quality"]["classification_rate"], 1.0)
        self.assertEqual(report["error_correction"]["correction_rate"], 0.5)
        self.assertFalse(report["model_weights_changed"])
        self.assertIn("субъективное переживание", report["not_proven"])

    def test_missing_self_model_does_not_claim_success(self):
        report = build_self_awareness_report(BenchmarkIn())
        self.assertEqual(report["checks_passed"], 0)
        self.assertEqual(report["score"], 0)
        self.assertIsNone(report["forecast_calibration"]["brier_score"])

    def test_unknown_evidence_is_not_silently_counted_as_verified(self):
        report = build_self_awareness_report(BenchmarkIn(
            evidence_items=[{"evidence": "trusted"}]
        ))
        self.assertEqual(report["evidence_quality"]["unknown"], 1)
        self.assertFalse(next(x for x in report["checks"] if x["id"] == "evidence_classification")["passed"])

    def test_invalid_forecast_trials_are_excluded(self):
        report = build_self_awareness_report(BenchmarkIn(
            forecast_trials=[{"confidence": 1.4, "outcome": "matched"},
                             {"confidence": 0.7, "outcome": "unknown"}]
        ))
        self.assertEqual(report["forecast_calibration"]["eligible_trials"], 0)

    def test_repeated_forecast_ids_count_only_latest_assessment(self):
        report = build_self_awareness_report(BenchmarkIn(
            forecast_trials=[
                {"forecast_id": "forecast-1", "confidence": 0.9, "outcome": "matched"},
                {"forecast_id": "forecast-1", "confidence": 0.2, "outcome": "not_matched"},
            ]
        ))
        calibration = report["forecast_calibration"]
        self.assertEqual(calibration["eligible_trials"], 1)
        self.assertEqual(calibration["unique_forecast_count"], 1)
        self.assertEqual(calibration["identified_forecasts"], 1)
        self.assertEqual(calibration["repeated_forecast_trials"], 1)
        self.assertEqual(calibration["brier_score"], 0.04)

    def test_latest_invalid_assessment_supersedes_older_valid_duplicate(self):
        report = build_self_awareness_report(BenchmarkIn(
            forecast_trials=[
                {"forecast_id": "forecast-1", "confidence": 0.9, "outcome": "matched"},
                {"forecast_id": "forecast-1", "confidence": 0.9, "outcome": "unknown"},
            ]
        ))
        calibration = report["forecast_calibration"]
        self.assertEqual(calibration["eligible_trials"], 0)
        self.assertEqual(calibration["repeated_forecast_trials"], 1)
        self.assertIsNone(calibration["brier_score"])

    def test_error_correction_requires_presented_error(self):
        report = build_self_awareness_report(BenchmarkIn(
            correction_trials=[{"error_detected": False, "corrected": True}]
        ))
        self.assertIsNone(report["error_correction"]["correction_rate"])


    def test_live_report_uses_explicit_server_record_counts_and_avoids_consciousness_claim(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {
                "identity": {"system": "VERSAL AI"},
                "capabilities": {"persistent_goals": True, "subjective_feelings": False,
                                 "autonomous_weight_training": False},
                "self_model": {"known_limits": ["no established subjective experience",
                                                  "no autonomous model-weight updates"]},
            },
            {
                "goals": 2, "active_goals": 1, "goal_history": 3,
                "experiences": 5, "correction_entries": 2,
                "correction_entries_with_outcome": 1, "forecasts": 4,
                "forecast_evaluations": 3,
                "forecast_evaluation_statuses": {"matched": 2, "not_matched": 1},
            },
        )
        self.assertEqual(report["source"], "server_loaded_owner_scoped_persistent_records")
        self.assertEqual(report["persistent_data"]["experiences"], 5)
        self.assertEqual(report["checks_passed"], 10)
        self.assertEqual(report["checks_total"], 10)
        self.assertIn("субъективное сознание", report["interpretation"])
        self.assertFalse(report["model_weights_changed"])

    def test_live_report_marks_empty_persistent_state_as_insufficient(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report({}, {})
        self.assertEqual(report["status"], "insufficient_data")
        self.assertEqual(report["checks_passed"], 0)
        self.assertEqual(report["checks_total"], 10)
        self.assertFalse(report["invariants"]["persistent_counts_consistent"])

    def test_live_audit_detects_contradictory_capability_claims(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {
                "identity": {"system": "VERSAL AI"},
                "capabilities": {"subjective_feelings": True, "autonomous_weight_training": True},
                "self_model": {"known_limits": ["no established subjective experience",
                                                  "no autonomous model-weight updates"]},
            },
            {"goals": 1, "active_goals": 1, "goal_history": 1, "experiences": 1,
             "correction_entries": 1, "correction_entries_with_outcome": 1,
             "forecasts": 1, "forecast_evaluations": 1,
             "forecast_evaluation_statuses": {"matched": 1}},
        )
        check = next(item for item in report["checks"]
                     if item["id"] == "capability_limit_consistency")
        self.assertFalse(check["passed"])

    def test_live_audit_detects_mismatched_forecast_status_totals(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {"identity": {"system": "VERSAL AI"}, "capabilities": {"chat": True},
             "self_model": {"known_limits": ["no established subjective experience",
                                               "no autonomous model-weight updates"]}},
            {"goals": 1, "active_goals": 1, "goal_history": 1, "experiences": 1,
             "correction_entries": 1, "correction_entries_with_outcome": 1,
             "forecasts": 1, "forecast_evaluations": 2,
             "forecast_evaluation_statuses": {"matched": 1}},
        )
        self.assertFalse(report["invariants"]["forecast_status_counts_reconcile"])
        self.assertFalse(next(item for item in report["checks"]
                              if item["id"] == "forecast_feedback_integrity")["passed"])

    def test_live_audit_detects_impossible_persistent_count_relationships(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {"identity": {"system": "VERSAL AI"}, "capabilities": {"chat": True},
             "self_model": {"known_limits": ["no established subjective experience",
                                               "no autonomous model-weight updates"]}},
            {"goals": 1, "active_goals": 2, "goal_history": 1, "experiences": 1,
             "correction_entries": 1, "correction_entries_with_outcome": 2,
             "forecasts": 1, "forecast_evaluations": 1,
             "forecast_evaluation_statuses": {"matched": 1}},
        )
        self.assertFalse(report["invariants"]["persistent_counts_consistent"])


    def test_live_audit_rejects_malformed_raw_count_types_without_crashing(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {"identity": {"system": "VERSAL AI"}, "capabilities": {"chat": True},
             "self_model": {"known_limits": ["no established subjective experience",
                                               "no autonomous model-weight updates"]}},
            {"goals": 1, "active_goals": 1, "goal_history": 1, "experiences": "1",
             "correction_entries": 1, "correction_entries_with_outcome": 0,
             "forecasts": 1, "forecast_evaluations": 1,
             "forecast_evaluation_statuses": {"matched": 1}},
        )
        self.assertFalse(report["invariants"]["persistent_counts_consistent"])
        self.assertEqual(report["persistent_data"]["experiences"], 0)
        self.assertFalse(next(item for item in report["checks"]
                              if item["id"] == "correction_outcome_integrity")["passed"])


    def test_live_audit_detects_orphaned_owner_records(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {"identity": {"system": "VERSAL AI"}, "capabilities": {"chat": True},
             "self_model": {"known_limits": ["no established subjective experience",
                                               "no autonomous model-weight updates"]}},
            {"goals": 1, "active_goals": 1, "goal_history": 2, "experiences": 1,
             "correction_entries": 0, "correction_entries_with_outcome": 0,
             "forecasts": 1, "forecast_evaluations": 2,
             "forecast_evaluation_statuses": {"matched": 2},
             "orphan_forecast_evaluations": 1, "orphan_goal_history_entries": 1},
        )
        self.assertFalse(report["invariants"]["owner_relationships_consistent"])
        check = next(item for item in report["checks"] if item["id"] == "owner_relationship_integrity")
        self.assertFalse(check["passed"])
        self.assertEqual(report["persistent_data"]["orphan_forecast_evaluations"], 1)

    def test_live_audit_detects_invalid_persisted_event_and_goal_states(self):
        from backend.app.self_awareness_benchmark import build_live_self_awareness_report
        report = build_live_self_awareness_report(
            {"identity": {"system": "VERSAL AI"}, "capabilities": {"chat": True},
             "self_model": {"known_limits": ["no established subjective experience",
                                               "no autonomous model-weight updates"]}},
            {"goals": 1, "active_goals": 1, "goal_history": 1, "experiences": 1,
             "correction_entries": 0, "correction_entries_with_outcome": 0,
             "forecasts": 1, "forecast_evaluations": 1,
             "forecast_evaluation_statuses": {"matched": 1},
             "invalid_experience_event_types": 1, "invalid_goal_states": 1},
        )
        self.assertFalse(report["invariants"]["record_schema_consistent"])
        self.assertFalse(next(item for item in report["checks"]
                              if item["id"] == "record_schema_integrity")["passed"])


    def test_live_endpoint_checks_owner_scoped_relationships_in_sqlite(self):
        import sqlite3
        from unittest.mock import patch
        from backend.app.consciousness_core import init_consciousness_db
        from backend.app.self_awareness_benchmark import run_live_self_awareness_benchmark

        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        init_consciousness_db(lambda: db)
        db.execute(
            "INSERT INTO versal_consciousness_goals "
            "(id, owner_id, title, description, priority, status) VALUES (?, ?, ?, ?, ?, ?)",
            ("goal-owner", "user:owner-a", "Owner goal", "", 3, "active"),
        )
        db.execute(
            "INSERT INTO versal_consciousness_goals "
            "(id, owner_id, title, description, priority, status) VALUES (?, ?, ?, ?, ?, ?)",
            ("goal-other", "user:other", "Other goal", "", 3, "active"),
        )
        db.execute(
            "INSERT INTO versal_consciousness_goal_history "
            "(owner_id, goal_id, action, snapshot_json) VALUES (?, ?, ?, ?)",
            ("user:owner-a", "goal-other", "updated", "{}"),
        )
        db.execute(
            "INSERT INTO versal_consciousness_forecasts "
            "(id, owner_id, scenario, horizon, forecast_json) VALUES (?, ?, ?, ?, ?)",
            ("forecast-other", "user:other", "Other forecast", "short", "{}"),
        )
        db.execute(
            "INSERT INTO versal_consciousness_forecast_evaluations "
            "(id, owner_id, forecast_id, outcome_status, observed_outcome) "
            "VALUES (?, ?, ?, ?, ?)",
            ("evaluation-owner", "user:owner-a", "forecast-other", "matched", "Observed"),
        )
        db.commit()

        try:
            with patch("backend.app.self_awareness_benchmark.connect", return_value=db):
                report = run_live_self_awareness_benchmark(
                    {"type": "user", "user_id": "owner-a"}
                )
            self.assertEqual(report["persistent_data"]["orphan_forecast_evaluations"], 1)
            self.assertEqual(report["persistent_data"]["orphan_goal_history_entries"], 1)
            self.assertFalse(report["invariants"]["owner_relationships_consistent"])
        finally:
            db.close()

    def test_unhashable_evidence_labels_are_counted_as_unknown(self):
        report = build_self_awareness_report(BenchmarkIn(
            evidence_items=[{"evidence": ["observed"]}, {"evidence": {"kind": "observed"}}]
        ))
        self.assertEqual(report["evidence_quality"]["unknown"], 2)

    def test_unhashable_forecast_outcomes_are_excluded(self):
        report = build_self_awareness_report(BenchmarkIn(
            forecast_trials=[{"confidence": 0.8, "outcome": ["matched"]},
                             {"confidence": 0.7, "outcome": {"matched": True}}]
        ))
        self.assertEqual(report["forecast_calibration"]["eligible_trials"], 0)


if __name__ == "__main__":
    unittest.main()
