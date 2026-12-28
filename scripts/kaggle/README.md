# VERSAL private Kaggle LoRA pilot

Kaggle owner: `ruslan97`  
Kernel slug: `ruslan97/versal-private-lora-pilot`  
Private training dataset slug (must be created first): `ruslan97/versal-training-data`

## What is prepared

- `train_lora.py` validates JSONL, rejects likely secrets and direct identifiers, deduplicates examples, and makes a deterministic train/validation split.
- `--check-only` runs the preflight without importing PyTorch, touching CUDA, or starting training.
- Actual training tunes LoRA adapter parameters only; it does not fetch chat history, call the VERSAL production API, or deploy/promote a model.
- A candidate is saved only when validation loss improves by the configured threshold. Promotion remains a separate human decision.

## One-time Kaggle account actions still required

The repository cannot create resources inside your Kaggle account without your own Kaggle authorization. Do not send API tokens or passwords in chat.

1. In Kaggle, create a **private dataset** named `versal-training-data`.
2. Upload `training-data/versal_synthetic_seed.jsonl` renamed to `train.jsonl`.
3. Ensure the dataset URL/slug is exactly `ruslan97/versal-training-data`.
4. In Kaggle, open **Code** and create/import the private kernel from this directory. The checked-in `kernel-metadata.json` already uses the Kaggle username and dataset slug.
5. Keep the kernel private. GPU is configured as NVIDIA T4; Internet is enabled only so Kaggle can fetch the public base model and install the training dependencies.

## Run order

First run preflight (no GPU training):
```bash
python train_lora.py --dataset /kaggle/input/versal-training-data/train.jsonl --check-only
```

Only after reviewing the preflight output, run the training job in Kaggle with GPU enabled. If the Kaggle image does not already contain compatible libraries, install compatible versions of `torch`, `transformers`, `peft`, `accelerate`, and `safetensors` in the notebook session before running the script. Do not use `trust_remote_code`.

## Current limits

The seed set contains 10 synthetic examples, which is enough for the current structural preflight but is **not a meaningful training corpus**. A real model-quality evaluation needs a larger, reviewed, non-sensitive dataset and a held-out evaluation set. No GPU run or model-quality claim is made by this repository change.

No paid API is required. Do not upload private chat history, credentials, personal data, or production database exports.
