import unittest

from backend.app.self_analysis import build_self_analysis_report, build_recursive_evolution_report


class SelfAnalysisTests(unittest.TestCase):
    def test_report_flags_partial_capabilities_and_missing_benchmark_baseline(self):
        report = build_self_analysis_report(
            {
                "items": [
                    {"id": "research", "name": "Research", "status": "partial", "status_label": "Частично доступно"},
                    {"id": "coding", "name": "Coding", "status": "planned", "status_label": "Только планирование"},
                ],
                "counts": {"available": 0, "partial": 1, "planned": 1},
                "ci": {"state": "available", "latest_run": {"status": "completed", "conclusion": "success"}},
            },
            {"chat_messages": 2, "memories": 1, "tasks": 0, "learning_proposals_pending": 0, "benchmark_runs": 0},
        )
        self.assertEqual(report["state"], "attention_required")
        self.assertEqual(report["summary"]["capabilities_partial"], 1)
        self.assertEqual(report["summary"]["capabilities_planned"], 1)
        self.assertIn("benchmark_baseline_missing", [item["id"] for item in report["findings"]])
        self.assertFalse(report["execution_policy"]["production_changed"])

    def test_unavailable_ci_and_missing_metrics_are_not_reported_as_success(self):
        report = build_self_analysis_report(
            {"items": [], "counts": {}, "ci": {"state": "unavailable"}},
            {"chat_messages": None, "memories": 0, "tasks": 0, "learning_proposals_pending": 0, "benchmark_runs": None},
        )
        ids = {item["id"] for item in report["findings"]}
        self.assertIn("ci_evidence_unavailable", ids)
        self.assertIn("benchmark_inventory_unavailable", ids)
        self.assertIn("runtime_inventory_incomplete", ids)
        self.assertEqual(report["state"], "attention_required")
        self.assertFalse(report["privacy"]["private_message_content_read"])

    def test_failed_ci_is_a_warning_and_pending_learning_needs_human_review(self):
        report = build_self_analysis_report(
            {"items": [], "counts": {}, "ci": {"state": "available", "latest_run": {"status": "completed", "conclusion": "failure"}}},
            {"chat_messages": 4, "memories": 2, "tasks": 1, "learning_proposals_pending": 3, "benchmark_runs": 1},
        )
        ids = {item["id"] for item in report["findings"]}
        self.assertIn("ci_latest_run_not_successful", ids)
        self.assertIn("learning_proposals_pending", ids)
        self.assertEqual(report["summary"]["warnings"], 1)



class RecursiveEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.registry = {
            "items": [
                {"id": "research", "name": "Research", "status": "available"},
                {"id": "coding", "name": "Coding", "status": "partial"},
            ],
            "counts": {"available": 1, "partial": 1, "planned": 0},
            "ci": {"state": "available", "latest_run": {"status": "completed", "conclusion": "success"}},
        }
        self.inventory = {
            "chat_messages": 10, "memories": 3, "tasks": 2,
            "learning_proposals_pending": 1, "benchmark_runs": 0,
        }

    def test_controller_prioritizes_missing_frozen_benchmark_without_provider_calls(self):
        report = build_recursive_evolution_report(self.registry, self.inventory, [], [])
        self.assertEqual(report["engine"], "VERSAL RECURSIVE EVOLUTION")
        self.assertEqual(report["stage"], "instrument")
        self.assertEqual(report["next_best_action"]["id"], "benchmark_baseline")
        self.assertEqual(report["execution_policy"]["provider_calls"], 0)
        self.assertFalse(report["execution_policy"]["code_executed"])
        self.assertFalse(report["execution_policy"]["production_changed"])
        self.assertFalse(report["execution_policy"]["private_conversation_data_read"])

    def test_controller_prioritizes_ci_failure_over_other_gaps(self):
        registry = dict(self.registry)
        registry["ci"] = {"state": "available", "latest_run": {"status": "completed", "conclusion": "failure"}}
        report = build_recursive_evolution_report(registry, self.inventory, [], [])
        self.assertEqual(report["next_best_action"]["id"], "ci_evidence")
        self.assertEqual(report["stage"], "stabilize")

    def test_controller_uses_recorded_experiment_outcomes_and_benchmark_delta(self):
        experiments = [
            {"name": "A", "status": "validated"},
            {"name": "B", "status": "rejected"},
            {"name": "C", "status": "validated"},
        ]
        benchmarks = [{
            "suite_version": "versal-practical-v3",
            "baseline_score": 0.7,
            "candidate_score": 0.8,
        }]
        report = build_recursive_evolution_report(self.registry, self.inventory, experiments, benchmarks)
        self.assertEqual(report["scorecard"]["benchmark"]["delta"], 0.1)
        self.assertEqual(report["scorecard"]["experiments"]["validated"], 2)
        self.assertEqual(report["learning_signal"], "positive")
        self.assertEqual(report["stage"], "measured_improvement")

    def test_controller_does_not_claim_positive_learning_from_rejected_experiments(self):
        report = build_recursive_evolution_report(
            self.registry, self.inventory,
            [{"name": "A", "status": "rejected"}, {"name": "B", "status": "rejected"}],
            [{"suite_version": "v1", "baseline_score": 0.8, "candidate_score": 0.7}],
        )
        self.assertEqual(report["learning_signal"], "negative")
        self.assertEqual(report["next_best_action"]["id"], "benchmark_regression")


if __name__ == "__main__":
    unittest.main()
