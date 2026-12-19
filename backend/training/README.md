# VERSAL LoRA training worker

This is a separate training worker. It supports a no-GPU-cost CPU LoRA mode and an optional 4-bit QLoRA mode when a free NVIDIA GPU is available. Do not install its ML stack in the lightweight Render API service.

## End-to-end flow

1. Collect only examples explicitly submitted to `/v1/training-data/examples`.
2. Require the data owner's consent and provenance declaration.
3. Review each example; only approved examples are exportable.
4. Export JSONL from `GET /v1/training-data/export?session_id=...`.
5. Keep the approved export on the computer where you will run training.
6. Install the CPU dependencies from `backend/training/requirements-cpu.txt` on an ordinary computer, or the optional GPU dependencies from `backend/training/requirements-training.txt` on a compatible NVIDIA machine.
7. Run the trainer with an openly available instruct model that has a Hugging Face chat template.
8. Evaluate the adapter on a separate, untouched holdout set before any serving rollout.

```bash
python -m pip install -r backend/training/requirements-cpu.txt
python backend/training/lora_trainer.py \
  --data versal-approved-training.jsonl \
  --base-model Qwen/Qwen2.5-0.5B-Instruct \
  --device cpu \
  --output ./versal-lora-run \
  --epochs 1 \
  --confirm-training
```

The example base model is a starting point, not a quality guarantee. Select hardware with sufficient VRAM for the chosen model. CPU mode uses ordinary full-precision base weights with only LoRA adapter weights trainable; it is slower and requires enough system RAM. Optional CUDA mode uses QLoRA (4-bit base weights plus trainable LoRA adapter weights). Neither mode updates upstream hosted Luna/Astra model weights. Both create a separate adapter for a compatible open-weight base model. The first run downloads the selected base model and therefore needs an internet connection; choose a small model to limit storage and RAM use.

## Safety and rollout

- The trainer requires explicit `--confirm-training`; `--device cpu` works without CUDA or paid compute.
- At least 10 reviewed examples are required by default.
- Only assistant target tokens contribute to loss; user/system prompt tokens are masked.
- The base model weights are frozen; only adapter weights are trained.
- Do not use private, copyrighted, or third-party material without the necessary rights and permission.
- Keep the holdout dataset separate from training data. Compare baseline and adapter on the same tests and check regressions before deployment.
- No automatic activation, production replacement, or upload of the trained adapter is performed.
