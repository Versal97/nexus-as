import unittest

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.unified_core import (
    LiveResponseBenchmarkIn,
    omega_response_benchmark_evaluate_single_endpoint,
)


class OmegaLiveResponseEndpointTests(unittest.TestCase):
    def test_endpoint_scores_actual_output_without_provider_call(self):
        body = LiveResponseBenchmarkIn(
            case_id="logic_001",
            answer="Yes",
            system_id="gpt-6-luna:high",
        )
        result = omega_response_benchmark_evaluate_single_endpoint(body)
        self.assertTrue(result["passed"])
        self.assertEqual(result["system_id"], "gpt-6-luna:high")
        self.assertEqual(result["provider_calls_by_evaluator"], 0)
        self.assertFalse(result["answer_key_exposed"])

    def test_endpoint_rejects_unknown_case(self):
        body = LiveResponseBenchmarkIn(
            case_id="logic_999",
            answer="Yes",
            system_id="test-model",
        )
        with self.assertRaises(HTTPException) as raised:
            omega_response_benchmark_evaluate_single_endpoint(body)
        self.assertEqual(raised.exception.status_code, 422)

    def test_endpoint_rejects_malformed_case_id(self):
        with self.assertRaises(ValidationError):
            LiveResponseBenchmarkIn(
                case_id="unknown_001",
                answer="Yes",
                system_id="test-model",
            )


if __name__ == "__main__":
    unittest.main()
