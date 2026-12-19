# VERSAL LoRA training worker

This is a separate GPU worker. Do not install its CUDA/ML stack in the Render API service:
the API remains lightweight and Render CPU instances are not the training host.

## End-to-end flow

1. Collect only examples explicitly submitted to `/v1/training-data/examples`.
2. Require the data owner's consent and provenance declaration.
3. Review each example; only approved examples are exportable.
4. Export JSONL from `GET /v1/training-data/export?session_id=...`.
5. Copy the export to a dedicated NVIDIA CUDA machine.
6. Install `backend/training/requirements-training.txt` in a fresh GPU environment.
7. Run the trainer below with an openly available instruct model that has a Hugging Face chat template.
8. Evaluate the adapter on a separate, untouched holdout set before any serving rollout.

```bash
python -m pip install -r backend/training/requirements-training.txt
python backend/training/lora_trainer.py \
  --data versal-approved-training.jsonl \
  --base-model Qwen/Qwen2.5-1.5B-Instruct \
  --output ./versal-lora-run \
  --epochs 3 \
  --confirm-training
```

The example base model is a starting point, not a quality guarantee. Select hardware with sufficient VRAM for the chosen model. Training uses QLoRA (4-bit base weights plus trainable LoRA adapter weights). It does not update the upstream hosted Luna/Astra model weights. It creates a separate adapter that can later be served with a compatible open-weight base model.

## Safety and rollout

- The trainer refuses to run without CUDA and explicit `--confirm-training`.
- At least 10 reviewed examples are required by default.
- Only assistant target tokens contribute to loss; user/system prompt tokens are masked.
- The base model weights are frozen; only adapter weights are trained.
- Do not use private, copyrighted, or third-party material without the necessary rights and permission.
- Keep the holdout dataset separate from training data. Compare baseline and adapter on the same tests and check regressions before deployment.
- No automatic activation, production replacement, or upload of the trained adapter is performed.
