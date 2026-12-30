#!/usr/bin/env python3
"""Validate the machine-readable, pre-data analysis-plan contract."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "analysis-plan.json"
REQUIRED_SECTIONS = [
    "## 1. Дизайн и единица наблюдения",
    "## 2. Исходы и estimands",
    "## 3. Основная модель",
    "## 4. Множественные сравнения",
    "## 5. Пропуски, исключения и нарушения протокола",
    "## 6. Планирование размера выборки",
    "## 7. Защита от смещения",
    "## 8. Отчётность и критерии вывода",
]

def validate(config, plan_text):
    errors = []
    if config.get("study_id") != "MF-API-MATRIX-EXP-001":
        errors.append("wrong study_id")
    if config.get("status") != "pre_data_specification_not_preregistered":
        errors.append("status must not imply preregistration or completed study")
    if config.get("groups") != ["A", "B", "C"] or config.get("reference_group") != "A":
        errors.append("group design/reference is inconsistent")
    if config.get("primary_outcome") != "positive_scenario_risk_detection":
        errors.append("primary outcome must match predicted_label positive/negative risk detection")
    if config.get("primary_contrasts") != ["C-A", "C-B"]:
        errors.append("both confirmatory contrasts must be declared")
    if config.get("minimum_effect_risk_difference") != 0.10:
        errors.append("minimum effect threshold drift")
    if config.get("confidence_level") != 0.95 or config.get("familywise_alpha") != 0.05:
        errors.append("confidence/alpha threshold drift")
    if config.get("multiplicity") != "Holm":
        errors.append("Holm multiplicity correction must be specified")
    if not config.get("participant_random_intercept") or not config.get("scenario_random_intercept") or not config.get("crossed_random_effects"):
        errors.append("crossed participant and scenario random intercepts are mandatory")
    if config.get("minimum_power") != 0.80:
        errors.append("minimum target power must be 80%")
    if config.get("planned_participants_per_group") * 3 != config.get("planned_total_participants"):
        errors.append("planned sample totals are inconsistent")
    if config.get("minimum_completion_fraction") != 0.80:
        errors.append("completion threshold drift")
    guardrails = config.get("guardrails", {})
    if guardrails.get("fpr_difference_upper_bound") != 0.05:
        errors.append("FPR guardrail drift")
    if guardrails.get("precision_difference_lower_bound") != -0.05:
        errors.append("precision guardrail drift")
    if guardrails.get("time_ratio_upper_bound") != 1.15:
        errors.append("time guardrail drift")
    h4 = config.get("h4", {})
    if h4.get("statistic") != "Krippendorff_alpha_nominal" or h4.get("target") != 0.80 or not h4.get("independent_ratings_required"):
        errors.append("H4 independent reliability specification incomplete")
    if config.get("confirmatory_data_available") is not False:
        errors.append("the repository must not imply confirmatory data exist")
    for section in REQUIRED_SECTIONS:
        if section not in plan_text:
            errors.append("missing plan section: " + section)
    if "синтетических симуляций мощности" not in plan_text.lower() or "не может быть сделан" not in plan_text.lower():
        errors.append("must explicitly distinguish simulation/code tests from evidence")
    return errors

def main():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    plan_text = (ROOT / "statistical-analysis-plan.md").read_text(encoding="utf-8")
    errors = validate(config, plan_text)
    if errors:
        print("ANALYSIS PLAN VALIDATION FAILED")
        for item in errors:
            print("- " + item)
        raise SystemExit(1)
    print("ANALYSIS PLAN VALIDATION PASSED")
    print("pre-data specification only; no empirical hypothesis is marked confirmed")

if __name__ == "__main__":
    main()
