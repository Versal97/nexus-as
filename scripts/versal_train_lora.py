#!/usr/bin/env python3
"""Train and evaluate a VERSAL LoRA adapter; never deploy it automatically."""
from __future__ import annotations

import argparse
import atexit
import json
import math
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from versal_training_data import load_jsonl, split_dataset


def parse_args():
    parser = argparse.ArgumentParser(description="Train a versioned VERSAL LoRA adapter.")
    parser.add_argument("--dataset", required=True, help="Curated JSONL dataset; see docs/NEURAL_TRAINING_RU.md")
    parser.add_argument("--base-model", required=True, help="Hugging Face model ID or local model directory")
    parser.add_argument("--output-dir", required=True, help="New, empty output directory for this candidate")
    parser.add_argument("--epochs", type=float, default=1.0)
    parser.add_argument("--learning-rate", type=float, default=2e-5)
    parser.add_argument("--max-length", type=int, default=1024)
    parser.add_argument("--min-improvement", type=float, default=0.005)
    parser.add_argument("--trust-remote-code", action="store_true",
                        help="Explicitly allow custom model code; disabled by default")
    return parser.parse_args()


def main():
    args = parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,200}", args.base_model):
        raise SystemExit("Invalid base-model identifier.")
    if not 0.1 <= args.epochs <= 5 or not 1e-6 <= args.learning_rate <= 1e-3:
        raise SystemExit("Training settings outside safe configured bounds.")
    if not 128 <= args.max_length <= 4096 or not 0 <= args.min_improvement <= 1:
        raise SystemExit("Invalid max-length or min-improvement.")
    raw_output = Path(args.output_dir).expanduser()
    if raw_output.is_symlink():
        raise SystemExit("Output directory cannot be a symlink.")
    output = raw_output.resolve()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise SystemExit("Output directory must not exist or must be empty.")

    rows = load_jsonl(args.dataset)
    train_rows, validation_rows = split_dataset(rows)

    try:
        import torch
        from torch.utils.data import Dataset
        from transformers import AutoModelForCausalLM, AutoTokenizer, Trainer, TrainingArguments
        from peft import LoraConfig, TaskType, get_peft_model
    except ImportError as exc:
        raise SystemExit("Install scripts/requirements-training.txt in a dedicated training environment.") from exc

    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU is required by this initial trainer; no CPU fallback is enabled.")
    use_bf16 = bool(torch.cuda.is_bf16_supported())
    use_fp16 = not use_bf16

    tokenizer = AutoTokenizer.from_pretrained(
        args.base_model, trust_remote_code=args.trust_remote_code
    )
    if tokenizer.pad_token is None:
        if tokenizer.eos_token is None:
            raise SystemExit("Tokenizer must define a pad token or EOS token.")
        tokenizer.pad_token = tokenizer.eos_token
    if tokenizer.eos_token is None:
        raise SystemExit("Tokenizer must define an EOS token.")

    def encode_rows(source_rows):
        encoded = []
        for row in source_rows:
            try:
                tokens = tokenizer.apply_chat_template(
                    row["messages"], tokenize=True, add_generation_prompt=False,
                    return_dict=True, return_assistant_tokens_mask=True,
                    truncation=True, max_length=args.max_length,
                )
            except (TypeError, ValueError) as exc:
                raise SystemExit(
                    "This model's chat template must support assistant token masks; "
                    "choose a compatible instruct model with {% generation %} markers."
                ) from exc
            input_ids = list(tokens["input_ids"])
            assistant_mask = tokens.get("assistant_masks")
            if assistant_mask is None or len(assistant_mask) != len(input_ids):
                raise SystemExit(
                    "Tokenizer did not return assistant_masks. Refusing to train on user/system text."
                )
            labels = [token if is_assistant else -100
                      for token, is_assistant in zip(input_ids, assistant_mask)]
            if len(input_ids) < 2 or all(label == -100 for label in labels):
                raise ValueError("An example has no trainable assistant tokens after tokenization.")
            encoded.append({
                "input_ids": input_ids,
                "attention_mask": list(tokens.get("attention_mask", [1] * len(input_ids))),
                "labels": labels,
            })
        return encoded

    class TokenDataset(Dataset):
        def __init__(self, items):
            self.items = items
        def __len__(self):
            return len(self.items)
        def __getitem__(self, index):
            return self.items[index]

    def collate(features):
        labels = [item["labels"] for item in features]
        model_inputs = [
            {"input_ids": item["input_ids"], "attention_mask": item["attention_mask"]}
            for item in features
        ]
        batch = tokenizer.pad(model_inputs, padding=True, return_tensors="pt")
        max_length = batch["input_ids"].shape[1]
        batch["labels"] = torch.tensor(
            [label + [-100] * (max_length - len(label)) for label in labels],
            dtype=torch.long,
        )
        return batch

    train_data = TokenDataset(encode_rows(train_rows))
    validation_data = TokenDataset(encode_rows(validation_rows))
    model = AutoModelForCausalLM.from_pretrained(
        args.base_model, torch_dtype=torch.bfloat16 if use_bf16 else torch.float16,
        trust_remote_code=args.trust_remote_code
    )
    model.config.use_cache = False
    available = {name.rsplit(".", 1)[-1] for name, _ in model.named_modules()}
    targets = [name for name in ("q_proj", "k_proj", "v_proj", "o_proj") if name in available]
    if not targets and "query_key_value" in available:
        targets = ["query_key_value"]
    if not targets:
        raise SystemExit("Could not identify supported attention projection layers for LoRA.")
    model = get_peft_model(model, LoraConfig(
        task_type=TaskType.CAUSAL_LM, r=8, lora_alpha=16, lora_dropout=0.05,
        target_modules=targets, bias="none"
    ))
    model.print_trainable_parameters()

    trainer_tmp = tempfile.TemporaryDirectory(prefix="versal-lora-trainer-")
    atexit.register(trainer_tmp.cleanup)
    training_args = TrainingArguments(
        output_dir=trainer_tmp.name,
        num_train_epochs=args.epochs,
        learning_rate=args.learning_rate,
        per_device_train_batch_size=1,
        per_device_eval_batch_size=1,
        gradient_accumulation_steps=8,
        gradient_checkpointing=True,
        evaluation_strategy="epoch",
        save_strategy="no",
        logging_strategy="steps",
        logging_steps=10,
        report_to=[],
        remove_unused_columns=False,
        bf16=use_bf16,
        fp16=use_fp16,
        dataloader_pin_memory=True,
        seed=42,
    )
    trainer = Trainer(
        model=model, args=training_args, train_dataset=train_data,
        eval_dataset=validation_data, data_collator=collate,
    )
    baseline_loss = float(trainer.evaluate()["eval_loss"])
    if not math.isfinite(baseline_loss):
        raise SystemExit("Baseline validation loss is not finite; refusing to train or promote this candidate.")
    trainer.train()
    candidate_loss = float(trainer.evaluate()["eval_loss"])
    trainer_tmp.cleanup()
    if not math.isfinite(candidate_loss):
        raise SystemExit("Candidate validation loss is not finite; refusing to promote this candidate.")
    improved = candidate_loss + args.min_improvement < baseline_loss
    report = {
        "format": "versal-lora-candidate-v1",
        "base_model": args.base_model,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "dataset_examples": len(rows),
        "training_examples": len(train_rows),
        "validation_examples": len(validation_rows),
        "baseline_validation_loss": baseline_loss,
        "candidate_validation_loss": candidate_loss,
        "minimum_required_improvement": args.min_improvement,
        "improved": improved,
        "lora_targets": targets,
        "training_loss_mask": "assistant_tokens_only",
        "epochs": args.epochs,
        "learning_rate": args.learning_rate,
        "promotion_status": "pending_human_review" if improved else "rejected_no_improvement",
        "automatic_production_deployment": False,
    }
    output.mkdir(parents=True, exist_ok=True)
    if improved:
        model.save_pretrained(output / "adapter")
        tokenizer.save_pretrained(output / "adapter")
    (output / "candidate-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if improved else 2


if __name__ == "__main__":
    raise SystemExit(main())
