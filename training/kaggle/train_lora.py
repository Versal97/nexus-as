"""Private Kaggle GPU pilot for VERSAL adapter training.

This script trains a small LoRA adapter from a user-curated JSONL dataset.
It never reads VERSAL chat history, calls the VERSAL API, uploads data, or
promotes an adapter into production.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import inspect
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
DEFAULT_DATA = "/kaggle/input/versal-training-data/train.jsonl"
MAX_ROWS = 20_000
MAX_TEXT_CHARS = 4_000
MAX_SEQUENCE_LENGTH = 512

# Reject records with obvious secrets or direct identifiers rather than
# attempting to guess what should be retained in a training corpus.
SENSITIVE_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}"),
    re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
    re.compile(r"(?i)\b(?:password|пароль|api[_ -]?key|токен)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
    re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)"),
)


def record_to_text(record: dict[str, Any]) -> str:
    """Accept either {'text': ...} or {'prompt': ..., 'completion': ...}."""
    if isinstance(record.get("text"), str):
        text = record["text"].strip()
    elif isinstance(record.get("prompt"), str) and isinstance(record.get("completion"), str):
        text = (
            "<|im_start|>user\n" + record["prompt"].strip()
            + "\n<|im_end|>\n<|im_start|>assistant\n"
            + record["completion"].strip() + "\n<|im_end|>"
        )
    else:
        return ""
    return text[:MAX_TEXT_CHARS].strip()


def load_records(path: Path) -> tuple[list[str], dict[str, int]]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {path}. Attach a private Kaggle dataset "
            "containing train.jsonl at /kaggle/input/versal-training-data/."
        )
    accepted: list[str] = []
    counts = {"read": 0, "accepted": 0, "empty_or_invalid": 0, "sensitive_rejected": 0}
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            counts["read"] += 1
            if counts["read"] > MAX_ROWS:
                raise ValueError(f"Dataset exceeds the {MAX_ROWS} record pilot limit.")
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}.") from exc
            text = record_to_text(item) if isinstance(item, dict) else ""
            if len(text) < 16:
                counts["empty_or_invalid"] += 1
                continue
            if any(pattern.search(text) for pattern in SENSITIVE_PATTERNS):
                counts["sensitive_rejected"] += 1
                continue
            accepted.append(text)
    counts["accepted"] = len(accepted)
    if len(accepted) < 10:
        raise ValueError(
            "At least 10 safe, valid records are required. "
            "Use a small, curated dataset; do not export raw chat history."
        )
    return accepted, counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train a private VERSAL LoRA adapter on Kaggle.")
    parser.add_argument("--dataset", default=DEFAULT_DATA)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", default="/kaggle/working/versal-lora-adapter")
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--max-length", type=int, default=MAX_SEQUENCE_LENGTH)
    parser.add_argument("--check-only", action="store_true", help="Validate data and GPU without downloading a model.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.epochs <= 0 or args.epochs > 3:
        raise ValueError("--epochs must be greater than 0 and no more than 3 for this pilot.")
    if args.max_length < 64 or args.max_length > 1024:
        raise ValueError("--max-length must be between 64 and 1024.")

    dataset, counts = load_records(Path(args.dataset))
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("PyTorch is expected in the Kaggle notebook image.") from exc

    gpu_info = []
    if torch.cuda.is_available():
        for index in range(torch.cuda.device_count()):
            gpu_info.append({
                "name": torch.cuda.get_device_name(index),
                "memory_gb": round(torch.cuda.get_device_properties(index).total_memory / (1024 ** 3), 2),
            })
    if not gpu_info and not args.check_only:
        raise RuntimeError("No GPU detected. In Kaggle Settings, select Accelerator → GPU.")

    report = {
        "engine": "VERSAL_KAGGLE_LORA_PILOT",
        "model": args.model,
        "gpu": gpu_info,
        "dataset": counts,
        "records_are_user_curated": True,
        "chat_history_imported": False,
        "external_api_calls": 0,
        "production_promotion": False,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if args.check_only:
        return

    # Kaggle's base image changes over time. Install the training stack only
    # when one of the required packages is absent; this requires notebook Internet.
    import importlib.util
    if any(importlib.util.find_spec(name) is None for name in ("datasets", "peft", "transformers", "accelerate")):
        subprocess.check_call([
            sys.executable, "-m", "pip", "install",
            "transformers>=4.45,<5", "peft>=0.13,<1",
            "datasets>=3,<5", "accelerate>=1,<2",
        ])

    from datasets import Dataset
    from peft import LoraConfig, TaskType
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        DataCollatorForLanguageModeling,
        Trainer,
        TrainingArguments,
    )

    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    split = Dataset.from_dict({"text": dataset}).train_test_split(test_size=0.1, seed=42)
    def tokenize_batch(batch):
        return tokenizer(batch["text"], truncation=True, max_length=args.max_length)
    tokenized = split.map(tokenize_batch, batched=True, remove_columns=["text"])

    model = AutoModelForCausalLM.from_pretrained(
        args.model,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    lora = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=8,
        lora_alpha=16,
        lora_dropout=0.05,
        bias="none",
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    )
    model.add_adapter(lora)

    output = Path(args.output)
    training_kwargs = dict(
        output_dir=str(output / "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        fp16=torch.cuda.is_available(),
        gradient_checkpointing=True,
        logging_steps=5,
        save_strategy="epoch",
        save_total_limit=1,
        report_to="none",
        seed=42,
        data_seed=42,
    )
    strategy_arg = "eval_strategy" if "eval_strategy" in inspect.signature(TrainingArguments).parameters else "evaluation_strategy"
    training_kwargs[strategy_arg] = "epoch"
    training_args = TrainingArguments(**training_kwargs)
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=tokenized["train"],
        eval_dataset=tokenized["test"],
        data_collator=DataCollatorForLanguageModeling(tokenizer=tokenizer, mlm=False),
    )
    trainer.train()
    metrics = trainer.evaluate()
    eval_loss = metrics.get("eval_loss")
    perplexity = math.exp(eval_loss) if isinstance(eval_loss, (int, float)) and eval_loss < 20 else None

    output.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(output / "adapter")
    tokenizer.save_pretrained(output / "adapter")
    manifest = {
        **report,
        "training": {
            "epochs": args.epochs,
            "max_sequence_length": args.max_length,
            "train_records": len(tokenized["train"]),
            "validation_records": len(tokenized["test"]),
            "metrics": metrics,
            "validation_perplexity": perplexity,
        },
        "artifact_type": "LoRA adapter; base model weights are not included",
        "promotion_status": "candidate_only_not_approved",
    }
    (output / "training-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"completed": True, "output": str(output), "manifest": manifest},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
