"""Private Kaggle GPU pilot for VERSAL's approved JSONL dataset.

Only LoRA adapter parameters are trained. No chat history is fetched, no
production API is called, and no candidate is automatically deployed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import tempfile
from pathlib import Path
from typing import Any

DEFAULT_DATA = "/kaggle/input/versal-training-data/train.jsonl"
DEFAULT_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
DEFAULT_OUTPUT = "/kaggle/working/versal-lora-candidate"
MAX_ROWS = 20_000
MAX_MESSAGE_CHARS = 20_000
SENSITIVE_PATTERNS = (
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}"),
    re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9]{20,})\b"),
    re.compile(r"(?i)\b(?:password|пароль|api[_ -]?key|токен)\s*[:=]\s*\S+"),
    re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b"),
    re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)"),
)


def validate_record(item: Any, line_number: int) -> dict[str, Any]:
    if not isinstance(item, dict) or set(item) != {"messages"}:
        raise ValueError(f"Line {line_number}: expected exactly one 'messages' field.")
    messages = item["messages"]
    if not isinstance(messages, list) or len(messages) < 2:
        raise ValueError(f"Line {line_number}: messages must include user and assistant.")
    clean = []
    previous = None
    for message in messages:
        if not isinstance(message, dict) or set(message) != {"role", "content"}:
            raise ValueError(f"Line {line_number}: each message needs role and content only.")
        role, content = message["role"], message["content"]
        if role not in {"system", "user", "assistant"} or not isinstance(content, str):
            raise ValueError(f"Line {line_number}: invalid role or content.")
        content = content.strip()
        if not content or len(content) > MAX_MESSAGE_CHARS:
            raise ValueError(f"Line {line_number}: empty or oversized message.")
        if role == "assistant" and previous != "user":
            raise ValueError(f"Line {line_number}: assistant message must follow a user message.")
        clean.append({"role": role, "content": content})
        previous = role
    if clean[-1]["role"] != "assistant" or not any(m["role"] == "user" for m in clean):
        raise ValueError(f"Line {line_number}: final turn must be assistant and include a user.")
    normalized = {"messages": clean}
    serialized = json.dumps(normalized, ensure_ascii=False, sort_keys=True)
    if any(pattern.search(serialized) for pattern in SENSITIVE_PATTERNS):
        raise ValueError(f"Line {line_number}: possible secret or direct identifier detected.")
    return normalized


def load_dataset(path: Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Dataset must be a regular file, not a symlink: {path}")
    rows, seen = [], set()
    counts = {"read": 0, "accepted": 0, "duplicates": 0}
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, 1):
            if not raw.strip():
                continue
            counts["read"] += 1
            if counts["read"] > MAX_ROWS:
                raise ValueError(f"Dataset exceeds {MAX_ROWS} non-empty rows.")
            try:
                item = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}.") from exc
            normalized = validate_record(item, line_number)
            fingerprint = hashlib.sha256(
                json.dumps(normalized, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            if fingerprint in seen:
                counts["duplicates"] += 1
                continue
            seen.add(fingerprint)
            rows.append(normalized)
    counts["accepted"] = len(rows)
    if len(rows) < 10:
        raise ValueError("At least 10 unique, safe, approved examples are required.")
    return rows, counts


def split_dataset(rows: list[dict[str, Any]], fraction: float = 0.1):
    if len(rows) < 10 or not 0.05 <= fraction <= 0.2:
        raise ValueError("Need at least 10 examples and validation fraction between 0.05 and 0.2.")
    ordered = sorted(rows, key=lambda x: json.dumps(x, ensure_ascii=False, sort_keys=True))
    count = max(1, round(len(ordered) * fraction))
    validation, train = ordered[:count], ordered[count:]
    if not train or not validation:
        raise ValueError("Dataset split produced an empty partition.")
    return train, validation


def parse_args():
    parser = argparse.ArgumentParser(description="Train a private VERSAL LoRA adapter on Kaggle.")
    parser.add_argument("--dataset", default=DEFAULT_DATA)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--output", default=DEFAULT_OUTPUT)
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--min-improvement", type=float, default=0.005)
    parser.add_argument("--check-only", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,200}", args.model):
        raise ValueError("Invalid Hugging Face model identifier.")
    if not 0.1 <= args.epochs <= 3 or not 1e-6 <= args.learning_rate <= 1e-3:
        raise ValueError("Training settings outside configured safe bounds.")
    if not 128 <= args.max_length <= 4096 or not 0 <= args.min_improvement <= 1:
        raise ValueError("Invalid sequence length or minimum improvement.")
    output = Path(args.output)
    if output.is_symlink() or (output.exists() and (not output.is_dir() or any(output.iterdir()))):
        raise ValueError("Output must be a new empty directory and cannot be a symlink.")

    rows, counts = load_dataset(Path(args.dataset))
    train_rows, validation_rows = split_dataset(rows)
    if args.check_only:
        report = {
            "engine": "VERSAL_KAGGLE_LORA_PILOT",
            "model": args.model,
            "gpu": [],
            "dataset": counts,
            "train_examples": len(train_rows),
            "validation_examples": len(validation_rows),
            "chat_history_imported": False,
            "production_api_calls": 0,
            "automatic_promotion": False,
            "preflight_only": True,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is required. Select GPU in Kaggle Notebook settings.")
    gpu = [
        {"name": torch.cuda.get_device_name(i),
         "memory_gb": round(torch.cuda.get_device_properties(i).total_memory / 1024**3, 2)}
        for i in range(torch.cuda.device_count())
    ]
    report = {
        "engine": "VERSAL_KAGGLE_LORA_PILOT",
        "model": args.model,
        "gpu": gpu,
        "dataset": counts,
        "train_examples": len(train_rows),
        "validation_examples": len(validation_rows),
        "chat_history_imported": False,
        "production_api_calls": 0,
        "automatic_promotion": False,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    try:
        from peft import LoraConfig, TaskType, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments
    except ImportError as exc:
        raise RuntimeError(
            "Install compatible transformers, peft, accelerate and safetensors packages first."
        ) from exc

    tokenizer = AutoTokenizer.from_pretrained(args.model, use_fast=True, trust_remote_code=False)
    if tokenizer.pad_token is None:
        if tokenizer.eos_token is None:
            raise RuntimeError("Tokenizer must define pad_token or eos_token.")
        tokenizer.pad_token = tokenizer.eos_token
    if tokenizer.eos_token is None:
        raise RuntimeError("Tokenizer must define eos_token.")

    def encode(source):
        encoded = []
        for row in source:
            try:
                tokens = tokenizer.apply_chat_template(
                    row["messages"], tokenize=True, add_generation_prompt=False,
                    return_dict=True, return_assistant_tokens_mask=True,
                    truncation=True, max_length=args.max_length,
                )
            except (TypeError, ValueError) as exc:
                raise RuntimeError(
                    "The model chat template must expose assistant token masks; refusing unsafe fallback."
                ) from exc
            ids = list(tokens["input_ids"])
            mask = tokens.get("assistant_masks")
            if mask is None or len(mask) != len(ids):
                raise RuntimeError("Tokenizer returned no valid assistant_masks.")
            labels = [token if active else -100 for token, active in zip(ids, mask)]
            if len(ids) < 2 or all(label == -100 for label in labels):
                raise ValueError("Example has no assistant tokens after tokenization.")
            encoded.append({"input_ids": ids,
                            "attention_mask": list(tokens.get("attention_mask", [1] * len(ids))),
                            "labels": labels})
        return encoded

    from torch.utils.data import Dataset
    class TokenDataset(Dataset):
        def __init__(self, items): self.items = items
        def __len__(self): return len(self.items)
        def __getitem__(self, index): return self.items[index]

    def collate(features):
        padded = tokenizer.pad(
            [{"input_ids": x["input_ids"], "attention_mask": x["attention_mask"]} for x in features],
            padding=True, return_tensors="pt",
        )
        width = padded["input_ids"].shape[1]
        padded["labels"] = torch.tensor(
            [x["labels"] + [-100] * (width - len(x["labels"])) for x in features],
            dtype=torch.long,
        )
        return padded

    train_data, validation_data = TokenDataset(encode(train_rows)), TokenDataset(encode(validation_rows))
    bf16 = bool(torch.cuda.is_bf16_supported())
    model = AutoModelForCausalLM.from_pretrained(
        args.model, torch_dtype=torch.bfloat16 if bf16 else torch.float16,
        trust_remote_code=False,
    )
    model.config.use_cache = False
    model.gradient_checkpointing_enable()
    module_names = {name.rsplit(".", 1)[-1] for name, _ in model.named_modules()}
    targets = [name for name in ("q_proj", "k_proj", "v_proj", "o_proj") if name in module_names]
    if not targets and "query_key_value" in module_names:
        targets = ["query_key_value"]
    if not targets:
        raise RuntimeError("No supported attention projection layers found for LoRA.")
    model = get_peft_model(model, LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=8, lora_alpha=16,
        lora_dropout=0.05, target_modules=targets, bias="none",
    ))

    with tempfile.TemporaryDirectory(prefix="versal-lora-trainer-") as tmp:
        kwargs = dict(
            output_dir=tmp, num_train_epochs=args.epochs, learning_rate=args.learning_rate,
            per_device_train_batch_size=1, per_device_eval_batch_size=1,
            gradient_accumulation_steps=8, gradient_checkpointing=True,
            save_strategy="no", logging_strategy="steps", logging_steps=10,
            report_to=[], remove_unused_columns=False, bf16=bf16, fp16=not bf16,
            seed=42, data_seed=42,
        )
        import inspect
        strategy_key = "eval_strategy" if "eval_strategy" in inspect.signature(TrainingArguments).parameters else "evaluation_strategy"
        kwargs[strategy_key] = "epoch"
        trainer = Trainer(
            model=model, args=TrainingArguments(**kwargs),
            train_dataset=train_data, eval_dataset=validation_data, data_collator=collate,
        )
        baseline_loss = float(trainer.evaluate()["eval_loss"])
        trainer.train()
        candidate_loss = float(trainer.evaluate()["eval_loss"])

    improved = math.isfinite(candidate_loss) and candidate_loss + args.min_improvement < baseline_loss
    result = {
        **report,
        "training": {
            "epochs": args.epochs, "learning_rate": args.learning_rate,
            "max_length": args.max_length, "lora_targets": targets,
            "loss_mask": "assistant_tokens_only",
            "baseline_validation_loss": baseline_loss,
            "candidate_validation_loss": candidate_loss,
            "minimum_required_improvement": args.min_improvement,
            "improved": improved,
        },
        "artifact_type": "LoRA adapter; base model weights are not included",
        "promotion_status": "pending_human_review" if improved else "rejected_no_improvement",
        "automatic_production_deployment": False,
    }
    if improved:
        output.mkdir(parents=True, exist_ok=False)
        model.save_pretrained(output / "adapter")
        tokenizer.save_pretrained(output / "adapter")
        (output / "candidate-report.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if improved else 2


if __name__ == "__main__":
    raise SystemExit(main())
