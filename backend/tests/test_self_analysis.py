import unittest

from backend.app.self_analysis import build_self_analysis_report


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


if __name__ == "__main__":
    unittest.main()
