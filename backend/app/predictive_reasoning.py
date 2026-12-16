"""VERSAL OMEGA predictive-reasoning protocol.

Structured forecasting discipline for relevant chat requests. This is not a
calibrated forecasting model and does not access future data.
"""

_FORECAST_CUES = (
    "forecast", "predict", "prediction", "scenario", "outlook", "projection",
    "what if", "will happen", "contingency", "прогноз", "предска", "что будет",
    "сценар", "вероятност", "перспектив", "последств", "будущ", "что если", "если произойдет", "если случится",
)


def is_forecasting_request(message: str) -> bool:
    value = (message or "").casefold()
    return any(cue in value for cue in _FORECAST_CUES)


def build_predictive_reasoning_guidance(message: str) -> str:
    if not is_forecasting_request(message):
        return ""
    return "\n".join([
        "VERSAL OMEGA 3.0 — PREDICTIVE AND COUNTERFACTUAL REASONING",
        "- Define the forecast target, time horizon, scope, and what outcome would count as success or failure.",
        "- Separate a forecast from a scenario; a scenario is a possibility, not a probability claim.",
        "- Establish a baseline using supplied or verifiable evidence; do not invent base rates, statistics, dates, or probabilities.",
        "- Compare at least three materially different scenarios when practical: baseline, adverse, and favorable.",
        "- For each scenario, state causal assumptions, dependencies, leading indicators, and events that would weaken or falsify it.",
        "- Use numeric probabilities only when evidence and a defensible method support them; otherwise use calibrated qualitative likelihood.",
        "- Identify reversible decisions, no-regret actions, and decision points that should wait for more evidence.",
        "- State what new evidence would change the forecast and how it should be updated when outcomes arrive.",
        "- Stress-test with counterfactuals and correlated-failure risks; avoid false precision.",
        "- For high-impact decisions, require independent expert review; never take external action or change production systems.",
        "- Do not claim access to the future, autonomous world simulation, or measured predictive accuracy unless implemented and evaluated.",
    ])


def predictive_reasoning_status() -> dict:
    return {
        "engine": "VERSAL OMEGA PREDICTIVE REASONING",
        "version": "1.0.0",
        "available": True,
        "activation": "forecasting_request_only",
        "capabilities": [
            "forecast_vs_scenario_separation", "baseline_and_horizon_definition",
            "multi_scenario_comparison", "causal_assumption_tracking",
            "leading_indicators", "falsification_conditions",
            "uncertainty_calibration_guidance", "forecast_update_conditions",
        ],
        "limitations": [
            "This is a reasoning protocol, not a calibrated forecasting model.",
            "No future data or external simulation is accessed by this module.",
            "Forecast accuracy must be measured against later observed outcomes.",
        ],
        "external_actions": False,
        "production_mutation": False,
        "human_review_required_for_high_impact": True,
    }
\n\n@router.get("/status", dependencies=[Depends(auth)])\ndef predictive_reasoning_status_route():\n    return predictive_reasoning_status()\n