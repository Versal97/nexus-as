# VERSAL Training Data Gate v1

This API creates a consent-gated, human-reviewed dataset curation path for the existing
LoRA trainer. It never reads or harvests chat history automatically.

## API
- `POST /v1/training-data/examples`: explicitly submit one example. The caller must
  affirm rights and permission with `consent_confirmed: true`.
- `GET /v1/training-data/examples?session_id=...&status=pending`: list examples for review.
- `POST /v1/training-data/examples/{id}/review`: approve or reject a pending example
  within the same session.
- `GET /v1/training-data/export?session_id=...`: download JSONL containing approved
  examples only.
- `GET /v1/training-data/status?session_id=...`: inspect pending/approved/rejected counts.

Every example is stored as pending. Approval is required before export. Rejected and
pending examples never enter the export. Session IDs scope both review and export.

## Data handling
Only explicitly submitted examples are stored. Do not submit passwords, private
conversations, sensitive personal information, copyrighted material without rights,
or third-party data without permission. Provenance is recorded as a caller declaration,
not independently verified. The API does not launch training, collect chats, deploy
adapters, or change model weights.

The exported JSONL matches the existing `scripts/versal_training_data.py` schema
and can be passed to the existing CUDA-only `scripts/versal_train_lora.py` workflow.
