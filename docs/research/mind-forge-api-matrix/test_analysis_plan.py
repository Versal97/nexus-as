import json
import unittest
from pathlib import Path
from validate_analysis_plan import CONFIG, validate

ROOT = Path(__file__).resolve().parent
PLAN = (ROOT / "statistical-analysis-plan.md").read_text(encoding="utf-8")

class AnalysisPlanTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))

    def test_committed_plan_is_consistent(self):
        self.assertEqual(validate(self.config, PLAN), [])

    def test_rejects_primary_outcome_schema_drift(self):
        self.config["primary_outcome"] = "positive_scenario_correct_detection"
        self.assertTrue(any("primary outcome" in e for e in validate(self.config, PLAN)))

    def test_rejects_missing_scenario_random_effect(self):
        self.config["scenario_random_intercept"] = False
        self.assertTrue(any("crossed participant" in e for e in validate(self.config, PLAN)))

    def test_rejects_threshold_drift(self):
        self.config["minimum_effect_risk_difference"] = 0.05
        self.assertTrue(any("minimum effect" in e for e in validate(self.config, PLAN)))

    def test_rejects_claim_of_confirmatory_data(self):
        self.config["confirmatory_data_available"] = True
        self.assertTrue(any("must not imply" in e for e in validate(self.config, PLAN)))

    def test_requires_holm_for_two_contrasts(self):
        self.config["multiplicity"] = "none"
        self.assertTrue(any("Holm" in e for e in validate(self.config, PLAN)))

if __name__ == "__main__":
    unittest.main()
