#!/usr/bin/env python3
"""Run VERSAL OMEGA's deterministic 70-case paired benchmark against local Ollama models.

No cloud provider, API key, production endpoint, or model-weight mutation is used.
Both models receive identical prompts and deterministic generation settings.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))

from backend.app.omega_response_benchmark import (
    ModelResponsesIn,
    PairedResponseBenchmarkIn,
    evaluate_paired_responses,
    get_response_benchmark,
    ollama_chat,
    validate_local_ollama_url,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--baseline-model", required=True)
    parser.add_argument("--candidate-model", required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--output", default="versal-omega-objective-70.json")
    args = parser.parse_args()

    endpoint = validate_local_ollama_url(args.ollama_url)
    baseline_model = args.baseline_model.strip()
    candidate_model = args.candidate_model.strip()
    if not baseline_model or not candidate_model or baseline_model == candidate_model:
        parser.error("Provide two different, non-empty model names.")
    if not 1 <= args.timeout <= 600:
        parser.error("--timeout must be between 1 and 600 seconds.")

    suite = get_response_benchmark()
    cases = suite["cases"]
    if suite.get("case_count") != 70 or len(cases) != 70:
        raise RuntimeError("The deterministic benchmark suite must contain exactly 70 cases.")

    baseline_responses: dict[str, str] = {}
    candidate_responses: dict[str, str] = {}
    total = len(cases) * 2
    for index, case in enumerate(cases, start=1):
        case_id = case["case_id"]
        prompt = case["prompt"]
        print(f"[{index:02d}/70] baseline: {case_id}", flush=True)
        baseline_responses[case_id] = ollama_chat(endpoint, baseline_model, prompt, args.timeout)
        print(f"[{index:02d}/70] candidate: {case_id}", flush=True)
        candidate_responses[case_id] = ollama_chat(endpoint, candidate_model, prompt, args.timeout)
        print(f"Completed {index * 2}/{total} model calls.", flush=True)

    paired = PairedResponseBenchmarkIn(
        baseline=ModelResponsesIn(system_id=baseline_model, responses=baseline_responses),
        candidate=ModelResponsesIn(system_id=candidate_model, responses=candidate_responses),
    )
    evaluation = evaluate_paired_responses(paired)
    report = {
        "benchmark": "VERSAL OMEGA deterministic objective benchmark",
        "suite_id": suite["suite_id"],
        "suite_version": suite["version"],
        "scope": suite["scope"],
        "run_metadata": {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "ollama_url": endpoint,
            "baseline_model": baseline_model,
            "candidate_model": candidate_model,
            "prompt_count": len(cases),
            "model_calls": total,
            "cloud_provider_calls": 0,
            "api_keys_required": False,
            "generation": {"temperature": 0, "seed": 42, "num_predict": 1200},
            "production_modified": False,
            "model_weights_modified": False,
        },
        "category_counts": suite["category_counts"],
        "limitations": suite["limitations"],
        "responses": {
            "baseline": baseline_responses,
            "candidate": candidate_responses,
        },
        "evaluation": evaluation,
    }
    destination = Path(args.output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "completed",
        "output": str(destination),
        "prompt_count": len(cases),
        "model_calls": total,
        "baseline_model": baseline_model,
        "candidate_model": candidate_model,
        "evaluation": evaluation,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
