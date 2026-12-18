#!/usr/bin/env python3
"""Run bounded, resumable VERSAL LoRA candidate experiments; never promote automatically."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from versal_training_data import load_jsonl, split_dataset

STATE_VERSION = 1
MAX_CYCLES = 20
MAX_MINUTES = 24 * 60


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                         encoding="utf-8")
    os.replace(temporary, path)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run a bounded series of independent LoRA candidates. No automatic promotion."
    )
    parser.add_argument("--dataset", action="append", required=True,
                        help="Curated JSONL dataset; repeat to rotate through approved datasets.")
    parser.add_argument("--base-model", required=True)
    parser.add_argument("--output-root", required=True,
                        help="Dedicated campaign directory; each candidate gets its own subdirectory.")
    parser.add_argument("--max-cycles", type=int, default=3)
    parser.add_argument("--max-total-minutes", type=int, default=360)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--min-improvement", type=float, default=0.005)
    parser.add_argument("--trust-remote-code", action="store_true")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate campaign settings and print the planned bounded run; do not train.")
    args = parser.parse_args(argv)
    if not 1 <= args.max_cycles <= MAX_CYCLES:
        parser.error(f"--max-cycles must be between 1 and {MAX_CYCLES}.")
    if not 1 <= args.max_total_minutes <= MAX_MINUTES:
        parser.error(f"--max-total-minutes must be between 1 and {MAX_MINUTES}.")
    if not 0.1 <= args.epochs <= 5:
        parser.error("--epochs must be between 0.1 and 5.")
    if not 1e-6 <= args.learning_rate <= 1e-3:
        parser.error("--learning-rate must be between 1e-6 and 1e-3.")
    if not 128 <= args.max_length <= 4096 or not 0 <= args.min_improvement <= 1:
        parser.error("Invalid max-length or min-improvement.")
    return args


def campaign_config(args: argparse.Namespace, datasets: list[str]) -> dict[str, Any]:
    return {
        "datasets": datasets, "base_model": args.base_model,
        "max_cycles": args.max_cycles, "max_total_minutes": args.max_total_minutes,
        "epochs": args.epochs, "learning_rate": args.learning_rate,
        "max_length": args.max_length, "min_improvement": args.min_improvement,
        "trust_remote_code": bool(args.trust_remote_code),
    }


def load_or_create_state(state_path: Path, config: dict[str, Any]) -> dict[str, Any]:
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
        if not isinstance(state, dict) or state.get("version") != STATE_VERSION:
            raise ValueError("Unsupported or invalid campaign state file.")
        if state.get("config") != config:
            raise ValueError("Campaign settings differ from saved state; use a new output-root.")
        if not isinstance(state.get("cycles"), list):
            raise ValueError("Campaign state has no valid cycles list.")
        return state
    return {
        "version": STATE_VERSION, "created_at": utc_now(), "updated_at": utc_now(),
        "config": config, "status": "ready", "cycles": [], "campaign_started_epoch": None,
        "promotion_policy": "manual_only", "automatic_production_deployment": False,
    }


def run_campaign(args: argparse.Namespace) -> int:
    dataset_paths = [Path(item).expanduser() for item in args.dataset]
    for path in dataset_paths:
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Dataset must be an existing regular file, not a symlink: {path}")
    datasets = [str(path.resolve()) for path in dataset_paths]
    raw_root = Path(args.output_root).expanduser()
    if raw_root.is_symlink():
        raise ValueError("Campaign output root cannot be a symlink.")
    root = raw_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        raise ValueError("Campaign output root must be a directory.")

    state_path = root / "campaign-state.json"
    lock_path = root / ".campaign.lock"
    try:
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError as exc:
        raise RuntimeError("Campaign lock exists; another run may be active. Check before removing the lock.") from exc
    os.close(lock_fd)
    try:
        config = campaign_config(args, datasets)
        state = load_or_create_state(state_path, config)
        if state.get("status") in {"stopped_after_candidate_failure", "completed_max_cycles"}:
            raise ValueError("This campaign is terminal; use a new output-root for a fresh campaign.")
        # Validate the full approved dataset before declaring a campaign ready.
        validated_counts = []
        for dataset_path in datasets:
            rows = load_jsonl(dataset_path)
            train_rows, validation_rows = split_dataset(rows)
            validated_counts.append({
                "dataset": dataset_path, "unique_examples": len(rows),
                "training_examples": len(train_rows), "validation_examples": len(validation_rows),
            })
        if args.dry_run:
            print(json.dumps({"config": config, "datasets": validated_counts,
                              "completed_cycles": len(state["cycles"]),
                              "next_cycle": len(state["cycles"]) + 1,
                              "will_train": False}, ensure_ascii=False, indent=2))
            return 0

        if not isinstance(state.get("campaign_started_epoch"), (int, float)):
            state["campaign_started_epoch"] = time.time()
        started = float(state["campaign_started_epoch"])
        state["status"] = "running"
        atomic_write_json(state_path, state)
        trainer = Path(__file__).with_name("versal_train_lora.py")
        for index in range(len(state["cycles"]), args.max_cycles):
            elapsed = time.time() - started
            if elapsed >= args.max_total_minutes * 60:
                state["status"] = "stopped_time_budget"
                break
            cycle_number = index + 1
            candidate_dir = root / f"candidate-{cycle_number:03d}"
            if candidate_dir.exists() and any(candidate_dir.iterdir()):
                raise ValueError(f"Candidate directory already contains files: {candidate_dir}")
            dataset = datasets[index % len(datasets)]
            command = [
                sys.executable, str(trainer), "--dataset", dataset,
                "--base-model", args.base_model, "--output-dir", str(candidate_dir),
                "--epochs", str(args.epochs), "--learning-rate", str(args.learning_rate),
                "--max-length", str(args.max_length), "--min-improvement", str(args.min_improvement),
            ]
            if args.trust_remote_code:
                command.append("--trust-remote-code")
            cycle = {"number": cycle_number, "dataset": dataset, "candidate_dir": str(candidate_dir),
                     "started_at": utc_now(), "status": "running"}
            state["cycles"].append(cycle)
            atomic_write_json(state_path, state)
            remaining = max(1, int(args.max_total_minutes * 60 - (time.time() - started)))
            try:
                completed = subprocess.run(command, check=False, capture_output=True, text=True,
                                           timeout=remaining, shell=False)
                cycle["exit_code"] = completed.returncode
                cycle["stdout_tail"] = completed.stdout[-4000:]
                cycle["stderr_tail"] = completed.stderr[-4000:]
                report_path = candidate_dir / "candidate-report.json"
                if report_path.is_file():
                    report = json.loads(report_path.read_text(encoding="utf-8"))
                    cycle["candidate_improved"] = report.get("improved") is True
                    cycle["promotion_status"] = report.get("promotion_status", "unknown")
                cycle["status"] = "completed" if completed.returncode == 0 else "rejected_or_failed"
            except subprocess.TimeoutExpired:
                cycle["status"] = "timed_out"
                state["status"] = "stopped_time_budget"
            cycle["finished_at"] = utc_now()
            state["updated_at"] = utc_now()
            atomic_write_json(state_path, state)
            if cycle["status"] != "completed":
                if state["status"] != "stopped_time_budget":
                    state["status"] = "stopped_after_candidate_failure"
                break
        else:
            state["status"] = "completed_max_cycles"
        if state["status"] == "running":
            state["status"] = "completed_max_cycles"
        state["updated_at"] = utc_now()
        state["automatic_production_deployment"] = False
        atomic_write_json(state_path, state)
        print(json.dumps({"status": state["status"], "completed_cycles": len(state["cycles"]),
                          "state_file": str(state_path),
                          "promotion_policy": "manual_only",
                          "automatic_production_deployment": False}, ensure_ascii=False, indent=2))
        return 0 if state["status"] == "completed_max_cycles" else 2
    finally:
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    args = parse_args()
    try:
        return run_campaign(args)
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Campaign stopped safely: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
