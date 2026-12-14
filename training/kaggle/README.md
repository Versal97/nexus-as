# VERSAL free Kaggle LoRA training pilot

This is an isolated, user-triggered training pilot. It does **not** connect to
the VERSAL production API, read chat history, transmit conversations, or
automatically promote model adapters.

## What it does

- Requests Kaggle's free GPU T4 ×2 accelerator (`NvidiaTeslaT4`).
- Fine-tunes a small `Qwen/Qwen2.5-0.5B-Instruct` base model using PEFT LoRA.
- Reads only a private, user-curated JSONL dataset attached to the notebook.
- Rejects records containing common credential patterns, email addresses, or
  phone-like identifiers.
- Writes a LoRA adapter and a training manifest to `/kaggle/working`.
- Reports validation loss/perplexity; it does not claim that a lower loss proves
  better assistant behavior.

## One-time Kaggle setup

1. Open https://www.kaggle.com/code and create a private notebook.
2. Upload this folder's `train_lora.py` and `kernel-metadata.json`, replacing
   `YOUR_KAGGLE_USERNAME` with your Kaggle username.
3. Attach a **private** Kaggle Dataset named `versal-training-data` with a
   `train.jsonl` file. Each line must be either
   `{"text":"training example"}` or
   `{"prompt":"user request","completion":"desired answer"}`.
4. In notebook settings select GPU. The metadata requests Kaggle's T4 ×2 pool;
   actual availability and quota are controlled by Kaggle.
5. Keep the notebook private. Review the dataset yourself before uploading.
6. Run the script. It downloads the base model and Python packages, so Internet
   must be enabled for the notebook session.

## Local / Kaggle commands

Validate the dataset and GPU without downloading a model:

```bash
python train_lora.py --check-only
```

Train the pilot:

```bash
pip install "transformers>=4.45,<5" "peft>=0.13,<1" "datasets>=3,<5" "accelerate>=1,<2"
python train_lora.py
```

The adapter and `training-manifest.json` are saved under
`/kaggle/working/versal-lora-adapter`. Download the output from Kaggle and
review it before any later integration.

## Safety and limitations

- Never upload raw conversation exports, credentials, personal contact data,
  medical/financial data, or other sensitive information.
- The script does not call external inference APIs and does not send results to
  Render or GitHub.
- The default base model is a small feasibility target, not a replacement for
  the production assistant.
- This is adapter fine-tuning, not training a foundation model from scratch.
- Kaggle GPU hours are limited and sessions are temporary. Free availability is
  not guaranteed.
- Training success is not a promotion decision. A separate benchmark suite,
  human review, compatibility checks, and rollback plan are required before
  serving any adapter.
- Kaggle account access, dataset attachment, GPU quota, and the actual run must
  be completed by the account owner. This repository change cannot activate
  your Kaggle account or consume GPU quota on your behalf.
