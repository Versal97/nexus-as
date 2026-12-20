"""Isolated contract tests for the provider-free AI6 collective adapter."""
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from backend.app.versal_ai6 import (
    AI6AssessmentIn,
    AI6CollectiveReviewIn,
    build_ai6_assessment,
    build_ai6_collective_review,
)


class AI6CollectiveIsolationTests(unittest.TestCase):
    def test_role_domains_are_isolated_and_deterministic(self):
        routing = {
            "selected_cores": [
                {"key": "software_engineering", "matched_terms": ["architecture"]},
                {"key": "safety", "matched_terms": ["safety"]},
                {"key": "communication", "matched_terms": ["user"]},
                {"key": "mathematics", "matched_terms": ["formula"]},
            ]
        }
        request = AI6CollectiveReviewIn(
            perspectives=["technical", "risk", "user_impact"]
        )
        with patch("backend.app.versal_ai6.coordinate_task", return_value=routing) as route:
            first = build_ai6_collective_review("bounded task", request)
            second = build_ai6_collective_review("bounded task", request)

        self.assertEqual(route.call_count, 2)
        self.assertEqual(first["roles"], second["roles"])
        self.assertEqual(first["adapter_id"], "collective_role_decomposition")
        roles = {item["role"]: item for item in first["roles"]}
        self.assertEqual(roles["technical"]["matched_domains"], [
            "software_engineering", "mathematics"
        ])
        self.assertEqual(roles["risk"]["matched_domains"], ["safety"])
        self.assertEqual(roles["user_impact"]["matched_domains"], ["communication"])
        self.assertNotIn("safety", roles["technical"]["matched_domains"])
        self.assertNotIn("communication", roles["risk"]["matched_domains"])

    def test_unmatched_perspective_is_explicit_not_fabricated(self):
        routing = {"selected_cores": []}
        with patch("backend.app.versal_ai6.coordinate_task", return_value=routing):
            result = build_ai6_collective_review(
                "unmatched task",
                AI6CollectiveReviewIn(perspectives=["risk"]),
            )
        self.assertEqual(result["roles"][0]["status"], "no_domain_match")
        self.assertEqual(result["roles"][0]["matched_domains"], [])
        self.assertEqual(result["roles"][0]["matched_terms"], [])

    def test_collective_adapter_has_no_execution_or_state_side_effects(self):
        routing = {
            "selected_cores": [
                {"key": "safety", "matched_terms": ["safety"]}
            ]
        }
        with patch("backend.app.versal_ai6.coordinate_task", return_value=routing):
            result = build_ai6_collective_review(
                "review", AI6CollectiveReviewIn(perspectives=["risk"])
            )
        self.assertFalse(result["synthesis_performed"])
        self.assertEqual(result["execution"], {
            "provider_calls": 0,
            "model_invocations": 0,
            "memory_write": False,
            "code_execution": False,
            "external_actions": False,
            "production_changes": False,
        })

    def test_assessment_invokes_collective_adapter_only_when_explicitly_requested(self):
        routing = {"selected_cores": []}
        with patch("backend.app.versal_ai6.coordinate_task", return_value=routing) as route:
            result = build_ai6_assessment(AI6AssessmentIn(
                task="review",
                collective_review=AI6CollectiveReviewIn(perspectives=["technical"]),
            ))
        # Assessment performs its normal plan routing plus the explicitly requested collective routing.
        self.assertEqual(route.call_count, 2)
        self.assertEqual(len(result["checks"]), 1)
        self.assertEqual(
            result["checks"][0]["adapter_id"], "collective_role_decomposition"
        )
        self.assertEqual(result["execution"]["provider_calls"], 0)
        self.assertFalse(result["execution"]["memory_write"])
        self.assertFalse(result["execution"]["external_actions"])

    def test_collective_input_rejects_duplicate_and_unknown_roles(self):
        with self.assertRaises(ValidationError):
            AI6CollectiveReviewIn(perspectives=["risk", "risk"])
        with self.assertRaises(ValidationError):
            AI6CollectiveReviewIn(perspectives=["technical", "untrusted_role"])


if __name__ == "__main__":
    unittest.main()
