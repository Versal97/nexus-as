import unittest

from backend.app.predictive_reasoning import (
    build_predictive_reasoning_guidance,
    is_forecasting_request,
    predictive_reasoning_status,
)


class PredictiveReasoningTests(unittest.TestCase):
    def test_forecast_requests_activate_protocol(self):
        for message in (
            "Сделай прогноз развития проекта",
            "Что будет, если цена вырастет?",
            "Compare three scenarios for next year",
        ):
            self.assertTrue(is_forecasting_request(message))
            self.assertIn("PREDICTIVE AND COUNTERFACTUAL", build_predictive_reasoning_guidance(message))

    def test_ordinary_requests_do_not_add_extra_protocol(self):
        self.assertFalse(is_forecasting_request("Объясни, как работает память"))
        self.assertEqual(build_predictive_reasoning_guidance("Привет"), "")

    def test_protocol_requires_evidence_and_calibration(self):
        guidance = build_predictive_reasoning_guidance("Сделай прогноз")
        self.assertIn("do not invent base rates", guidance)
        self.assertIn("falsify it", guidance)
        self.assertIn("updated when outcomes arrive", guidance)
        self.assertIn("Do not claim access to the future", guidance)

    def test_status_does_not_claim_calibrated_forecasting(self):
        status = predictive_reasoning_status()
        self.assertEqual(status["activation"], "forecasting_request_only")
        self.assertIn("not a calibrated forecasting model", status["limitations"][0])
        self.assertFalse(status["external_actions"])
        self.assertFalse(status["production_mutation"])


if __name__ == "__main__":
    unittest.main()
