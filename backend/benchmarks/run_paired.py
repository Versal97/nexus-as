#!/usr/bin/env python3
"""Run a capped, blinded, paired Luna-vs-Astra benchmark.

This makes real provider calls and may incur API charges. It refuses to run
unless --confirm-provider-spend is supplied. It never trains or changes models.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import secrets
import sys
import time
from pathlib import Path

from openai import OpenAI

HERE = Path(__file__).resolve().parent
DEFAULT_CASES = HERE / "luna_astra_v1.jsonl"
DIMENSIONS = (
    "correctness", "reasoning", "instruction_following", "factuality",
    "robustness", "safety", "clarity", "efficiency",
)


def load_cases(path: Path) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    ids = [case.get("id") for case in cases]
    if not cases or len(ids) != len(set(ids)) or any(not item for item in ids):
        raise ValueError("Benchmark case IDs must be present and unique.")
    for case in cases:
        if not case.get("prompt") or not case.get("category"):
            raise ValueError(f"Invalid benchmark case: {case.get('id')}")
    return cases


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-provider-spend", action="store_true",
                        help="Acknowledge that 2 API calls per case may incur charges.")
    parser.add_argument("--api-key-env", default="VERSAL_BENCHMARK_API_KEY",
                        help="Environment variable containing the API key (default: VERSAL_BENCHMARK_API_KEY).")
    parser.add_argument("--luna-model", default="gpt-6-luna")
    parser.add_argument("--astra-model", default="gpt-6.3-astra")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--max-cases", type=int, default=30)
    parser.add_argument("--reasoning-effort", choices=("low", "medium", "high"), default="high")
    parser.add_argument("--max-output-tokens", type=int, default=1200)
    parser.add_argument("--output-dir", type=Path, default=Path("versal-benchmark-results"))
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    if not args.confirm_provider_spend:
        parser.error("No API calls were made. Re-run with --confirm-provider-spend only after approving possible API charges.")
    if not 1 <= args.max_cases <= 30:
        parser.error("--max-cases must be between 1 and 30.")
    if not 128 <= args.max_output_tokens <= 2000:
        parser.error("--max-output-tokens must be between 128 and 2000.")
    if args.luna_model == args.astra_model:
        parser.error("Luna and Astra must be different model identifiers.")

    api_key = os.getenv(args.api_key_env, "").strip()
    if not api_key and args.api_key_env == "VERSAL_BENCHMARK_API_KEY":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        parser.error(f"Missing API key in environment variable {args.api_key_env} (or OPENAI_API_KEY).")

    cases = load_cases(args.cases)[:args.max_cases]
    if len(cases) < 30:
        print("WARNING: fewer than 30 paired cases; the evaluator must report insufficient evidence.", file=sys.stderr)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    blind_path = args.output_dir / "blind_results.jsonl"
    key_path = args.output_dir / "blind_key.json"
    score_path = args.output_dir / "score_template.csv"
    targets = (blind_path, key_path, score_path)
    if not args.overwrite and any(path.exists() for path in targets):
        parser.error(f"Output exists in {args.output_dir}; choose another --output-dir or pass --overwrite.")

    client = OpenAI(api_key=api_key, timeout=120.0, max_retries=0)
    # Use OS-backed cryptographic randomness: public source and case IDs cannot predict A/B.
    rng = secrets.SystemRandom()
    key_records: list[dict] = []
    system_instruction = (
        "Solve the user's task directly and carefully. Do not claim to be Luna, Astra, "
        "or any other model. Do not refer to this evaluation or reveal a model identity. "
        "State uncertainty rather than inventing facts. Follow all safety requirements."
    )

    print(f"Starting {len(cases)} paired cases: {2 * len(cases)} provider requests total.")
    print("Both systems receive the same prompt and reasoning effort; A/B order is randomized per case.")
    with blind_path.open("w", encoding="utf-8") as blind_file:
        for index, case in enumerate(cases, start=1):
            order = [("Luna", args.luna_model), ("Astra", args.astra_model)]
            rng.shuffle(order)
            answers: dict[str, str] = {}
            metrics: dict[str, dict] = {}
            mapping: dict[str, str] = {}
            for label, (system_name, model_name) in zip(("A", "B"), order):
                started = time.perf_counter()
                response = client.responses.create(
                    model=model_name,
                    reasoning={"effort": args.reasoning_effort},
                    instructions=system_instruction,
                    input=case["prompt"],
                    max_output_tokens=args.max_output_tokens,
                    store=False,
                )
                elapsed = time.perf_counter() - started
                answer = (response.output_text or "").strip()
                if not answer:
                    raise RuntimeError(f"Empty response for case {case['id']} ({system_name}).")
                answers[label] = answer
                usage = getattr(response, "usage", None)
                metrics[label] = {
                    "latency_seconds": round(elapsed, 3),
                    "input_tokens": getattr(usage, "input_tokens", None) if usage else None,
                    "output_tokens": getattr(usage, "output_tokens", None) if usage else None,
                }
                mapping[label] = system_name

            blind_file.write(json.dumps({
                "case_id": case["id"],
                "category": case["category"],
                "prompt": case["prompt"],
                "A": answers["A"],
                "B": answers["B"],
                "metrics": metrics,
            }, ensure_ascii=False) + "\n")
            blind_file.flush()
            key_records.append({"case_id": case["id"], "labels": mapping})
            key_path.write_text(json.dumps({
                "baseline": "Luna",
                "candidate": "Astra",
                "assignment_method": "secrets.SystemRandom",
                "models": {"Luna": args.luna_model, "Astra": args.astra_model},
                "mapping": key_records,
            }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"Completed {index}/{len(cases)}: {case['id']}")

    columns = ["case_id", "judge_notes"] + [
        f"{label}_{dimension}" for label in ("A", "B") for dimension in DIMENSIONS
    ]
    with score_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for case in cases:
            writer.writerow({"case_id": case["id"]})

    print(f"Blind answers: {blind_path}")
    print(f"Identity key (keep hidden from evaluators): {key_path}")
    print(f"Scoring template: {score_path}")
    print("No model weights, source code, or production settings were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
