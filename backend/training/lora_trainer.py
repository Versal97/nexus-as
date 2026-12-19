"""Train a VERSAL LoRA adapter from the consent-reviewed JSONL export.

Run on a dedicated NVIDIA CUDA machine, not in the lightweight Render API process.
The base model must be an openly available causal LM with a compatible chat template.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load_training_records(path: str | Path, minimum: int = 10) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}") from exc
            messages = item.get("messages") if isinstance(item, dict) else None
            if not isinstance(messages, list) or len(messages) < 2:
                raise ValueError(f"Line {line_number}: expected a messages array")
            for index, message in enumerate(messages):
                if not isinstance(message, dict) or message.get("role") not in {"system", "user", "assistant"}:
                    raise ValueError(f"Line {line_number}: invalid message at index {index}")
            if messages[-1]["role"] != "assistant":
                raise ValueError(f"Line {line_number}: final message must be assistant")
            if not any(message["role"] == "user" for message in messages):
                raise ValueError(f"Line {line_number}: user message is required")
            for index, message in enumerate(messages):
                if not isinstance(message.get("content"), str) or not message["content"].strip():
                    raise ValueError(f"Line {line_number}: empty message at index {index}")
                if message["role"] == "system" and index != 0:
                    raise ValueError(f"Line {line_number}: system message must be first")
                if message["role"] == "assistant" and (index == 0 or messages[index - 1].get("role") != "user"):
                    raise ValueError(f"Line {line_number}: assistant must follow a user message")
            records.append({"messages": messages})
    if len(records) < minimum:
        raise ValueError(f"At least {minimum} approved examples are required; found {len(records)}")
    return records


def build_assistant_turns(records: list[dict[str, Any]], tokenizer: Any, max_length: int) -> list[dict[str, list[int]]]:
    """Create one causal-LM example per assistant turn and mask prompt tokens."""
    examples: list[dict[str, list[int]]] = []
    for record in records:
        messages = record["messages"]
        for index, message in enumerate(messages):
            if message["role"] != "assistant":
                continue
            context = messages[:index]
            full = messages[: index + 1]
            prompt_ids = tokenizer.apply_chat_template(
                context, tokenize=True, add_generation_prompt=True
            )
            full_ids = tokenizer.apply_chat_template(
                full, tokenize=True, add_generation_prompt=False
            )
            if len(full_ids) <= len(prompt_ids):
                continue
            full_ids = full_ids[:max_length]
            prompt_length = min(len(prompt_ids), len(full_ids))
            labels = [-100] * prompt_length + full_ids[prompt_length:]
            if not any(token != -100 for token in labels):
                continue
            examples.append({"input_ids": full_ids, "labels": labels})
    if not examples:
        raise ValueError("No assistant target tokens were produced; check the base model chat template")
    return examples


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a VERSAL LoRA adapter")
    parser.add_argument("--data", required=True, help="Approved VERSAL JSONL export")
    parser.add_argument("--base-model", required=True, help="Hugging Face causal-LM model ID")
    parser.add_argument("--output", default="./versal-lora-adapter")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--max-length", type=int, default=2048)
    parser.add_argument("--minimum-examples", type=int, default=10)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto",
                        help="Use CPU for a no-GPU-cost run, or CUDA when a free GPU is available")
    parser.add_argument("--confirm-training", action="store_true",
                        help="Explicitly confirm GPU use and any provider/hardware costs")
    args = parser.parse_args()
    if not args.confirm_training:
        parser.error("Training is disabled until --confirm-training is supplied")
    if args.epochs <= 0 or args.epochs > 10 or args.max_length < 128 or args.max_length > 8192:
        parser.error("epochs must be 0..10 and max-length must be 128..8192")

    import torch
    use_cuda = torch.cuda.is_available() and args.device != "cpu"
    if args.device == "cuda" and not torch.cuda.is_available():
        raise SystemExit("CUDA was requested but no NVIDIA GPU is available.")
    from datasets import Dataset
    from peft import LoraConfig, get_peft_model
    from transformers import (
        AutoModelForCausalLM,
        AutoTokenizer,
        BitsAndBytesConfig,
        Trainer,
        TrainingArguments,
    )

    records = load_training_records(args.data, args.minimum_examples)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model, use_fast=True)
    if not getattr(tokenizer, "chat_template", None):
        raise SystemExit("The selected base model has no chat_template; choose a compatible instruct model.")
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    examples = build_assistant_turns(records, tokenizer, args.max_length)
    dataset = Dataset.from_list(examples)

    if use_cuda:
        from transformers import BitsAndBytesConfig
        from peft import prepare_model_for_kbit_training
        quantization = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16,
            bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            args.base_model,
            quantization_config=quantization,
            device_map="auto",
        )
        model = prepare_model_for_kbit_training(model)
    else:
        model = AutoModelForCausalLM.from_pretrained(args.base_model, torch_dtype=torch.float32)
    model.config.use_cache = False
    model = get_peft_model(
        model,
        LoraConfig(
            r=16,
            lora_alpha=32,
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
            target_modules="all-linear",
        ),
    )
    model.print_trainable_parameters()

    class PaddingCollator:
        def __call__(self, batch):
            width = max(len(row["input_ids"]) for row in batch)
            input_ids, labels, masks = [], [], []
            for row in batch:
                pad = width - len(row["input_ids"])
                input_ids.append(row["input_ids"] + [tokenizer.pad_token_id] * pad)
                labels.append(row["labels"] + [-100] * pad)
                masks.append([1] * len(row["input_ids"]) + [0] * pad)
            return {
                "input_ids": torch.tensor(input_ids, dtype=torch.long),
                "labels": torch.tensor(labels, dtype=torch.long),
                "attention_mask": torch.tensor(masks, dtype=torch.long),
            }

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    training_args = TrainingArguments(
        output_dir=str(output / "checkpoints"),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=1,
        gradient_accumulation_steps=8,
        learning_rate=2e-4,
        logging_steps=5,
        save_strategy="epoch",
        save_total_limit=2,
        gradient_checkpointing=True,
        fp16=use_cuda and not torch.cuda.is_bf16_supported(),
        bf16=use_cuda and torch.cuda.is_bf16_supported(),
        report_to="none",
        remove_unused_columns=False,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        data_collator=PaddingCollator(),
    )
    result = trainer.train()
    model.save_pretrained(output / "adapter")
    tokenizer.save_pretrained(output / "adapter")
    manifest = {
        "base_model": args.base_model,
        "method": "QLoRA" if use_cuda else "LoRA-CPU",
        "device": "cuda" if use_cuda else "cpu",
        "adapter": "LoRA",
        "training_examples": len(records),
        "assistant_turns": len(examples),
        "epochs": args.epochs,
        "max_length": args.max_length,
        "train_loss": result.training_loss,
        "base_model_weights_modified": False,
        "adapter_weights_created": True,
        "requires_holdout_evaluation_before_activation": True,
    }
    (output / "training-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
