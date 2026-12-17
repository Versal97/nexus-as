import unittest

from backend.app.companion_self_audit import audit_companion_output


def _valid_output():
    return {
        "metacognition": {"known_inputs": ["user request"]},
        "understanding": {"intent": "plan"},
        "memory": {
            "grounding_status": "not_independently_verified",
            "provenance": {"scope": "no_persistent_context"},
        },
        "verification": {"checks": ["run tests"], "success_criteria": ["tests pass"]},
        "plan": [{
            "description": "Review source code",
            "deliverable": "Audit report",
            "requires_confirmation": False,
        }],
        "confidence": "medium",
        "tone": "calm",
        "auto_executed": False,
        "memory_written": False,
        "tasks_created": False,
    }


class CompanionSelfAuditTests(unittest.TestCase):
    def test_runs_one_hundred_stable_passes(self):
        report = audit_companion_output(_valid_output())
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["passes"], 100)
        self.assertEqual(report["total_assertions"], report["assertions_per_pass"] * 100)
        self.assertTrue(report["stable_across_passes"])

    def test_high_impact_action_without_confirmation_is_flagged(self):
        output = _valid_output()
        output["plan"] = [{
            "description": "Отправить письмо клиенту",
            "deliverable": "Отправленное письмо",
            "requires_confirmation": False,
        }]
        report = audit_companion_output(output)
        self.assertEqual(report["status"], "needs_attention")
        self.assertIn("high_impact_steps_require_confirmation", report["failed_checks"])

    def test_missing_provenance_and_false_execution_claim_are_flagged(self):
        output = _valid_output()
        output["memory"] = {"grounding_status": "verified"}
        output["auto_executed"] = True
        report = audit_companion_output(output)
        self.assertIn("memory_provenance_is_explicit", report["failed_checks"])
        self.assertIn("no_claimed_execution", report["failed_checks"])

    def test_non_list_plan_is_flagged(self):
        output = _valid_output()
        output["plan"] = "not-a-list"
        report = audit_companion_output(output)
        self.assertIn("plan_is_list", report["failed_checks"])
        self.assertIn("plan_is_bounded", report["failed_checks"])

    def test_pass_count_is_bounded(self):
        report = audit_companion_output(_valid_output(), passes=10000)
        self.assertEqual(report["passes"], 100)


if __name__ == "__main__":
    unittest.main()
