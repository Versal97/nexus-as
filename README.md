# VERSAL AI

**VERSAL AI** is a web-based AI application and backend maintained in this repository. The frontend is a Progressive Web App (PWA); the backend is a FastAPI service.

## Live deployment

- PWA (GitHub Pages): https://versal97.github.io/nexus-as/
- PWA (Render): https://nexus-ai-iphone.onrender.com
- API: https://nexus-ai-api-5zcj.onrender.com
- API health endpoint: https://nexus-ai-api-5zcj.onrender.com/health
- OpenAPI schema: https://nexus-ai-api-5zcj.onrender.com/openapi.json

The API and PWA are deployed separately. A successful frontend deployment does not by itself prove that every provider-backed feature is configured or available.

## Repository layout

- `web/` — PWA interface, styles, service worker, and browser-side modules.
- `backend/app/` — FastAPI application and VERSAL capability modules.
- `backend/tests/` — backend and integration-contract tests.
- `backend/benchmarks/` — reproducible model and response evaluation utilities.
- `.github/workflows/` — CI, isolated candidate checks, deployment checks, learning jobs, and encrypted database backups.
- `render.yaml` — Render Blueprint template for the API and static PWA services.

## Main capability areas

The backend contains modules for conversation, evidence-based research, Mind Forge synthesis, reasoning and scientific modelling, project workspaces, document extraction, memory, Living Brain task tracking, learning/evolution proposals, speech controls, and answer verification.

The evidence-backed capability registry is the source of truth for the current implementation state. It distinguishes available, partial, and planned capabilities and records relevant conditions. A module or UI entry is not proof that an external provider, device feature, or production workflow is configured.

Important limitations:
- Provider-backed features require the corresponding server-side provider configuration and quota.
- Speech output can use local iOS/Safari voices; available voices and quality depend on the device and browser. A custom cloned voice is not implied.
- Project code workspaces are session-scoped. Production repository changes are handled through reviewed changes and CI, not arbitrary shell execution on the API host.
- Research and learning proposals that require human review remain pending until an authorized person decides.
- A PWA is not a native iOS App Store application.

## Development and checks

The main CI workflow runs on pushes to `main` and pull requests targeting `main`. It checks Python and JavaScript syntax, runs the backend unit-test suite, and verifies selected frontend/API contracts.

From the repository root, the backend test suite can be run with:

```bash
python -m unittest discover -s backend/tests -v
```

The isolated candidate lab is a separate safety gate. Its success is evidence for the exact commit and tested scope; it is not proof that every registered capability has been exercised against a live provider or device.

## Deployment

The existing production services are connected to the `main` branch:

- Render API service: `nexus-ai-api` (root directory `backend/`, Docker).
- Render static PWA service: `nexus-ai-iphone` (root directory `web/`).
- GitHub Pages also publishes the PWA from the repository.

For a new environment, review `render.yaml` and configure the required environment variables in the hosting provider's secret manager. Do not copy secret values into this repository, documentation, issues, or chat messages. The Blueprint file is a deployment template; it should not be assumed to describe every manually configured variable in an existing service.

## Encrypted database backups

The workflow `.github/workflows/free-database-backup.yml` supports scheduled and manual runs. It retrieves the database snapshot from the authenticated API, checks SQLite integrity, encrypts the snapshot, creates an HMAC authentication sidecar, performs a decrypt-and-integrity round-trip check in the temporary runner, and uploads only the encrypted database and HMAC sidecar as a GitHub Actions artifact.

Required repository Actions secrets:
- `NEXUS_BACKUP_TOKEN` (the workflow also accepts `VERSAL_BACKUP_TOKEN` as a fallback).
- `VERSAL_BACKUP_ENCRYPTION_KEY`.

Artifacts are retained for 90 days. Keep the encryption key securely: without the same key, the backup cannot be decrypted. The workflow's round-trip test validates the generated artifact on the runner; it does not replace a separately rehearsed disaster-recovery procedure against an isolated restore target.

### Local restore procedure

1. Download the `versal-ai-encrypted-sqlite-backup` artifact from a successful backup run and extract both files: `versal-ai-backup.sqlite3.enc` and `versal-ai-backup.sqlite3.enc.hmac`.
2. On a trusted computer with Python 3 and OpenSSL installed, set `VERSAL_BACKUP_ENCRYPTION_KEY` in the local environment using the same secret stored in GitHub Actions. Do not put the key in a command-line argument, source file, or repository.
3. Restore to a new local file:

   ```bash
   python scripts/restore_encrypted_backup.py \
     versal-ai-backup.sqlite3.enc \
     versal-ai-backup.sqlite3.enc.hmac \
     ./versal-ai-restored.sqlite3
   ```

4. The utility verifies the HMAC before decryption, checks SQLite integrity, and refuses to overwrite an existing destination. It does not connect to Render or modify production.
5. Inspect the restored database in isolation before planning any recovery. A production restore requires a separate, explicitly approved operational procedure and a fresh backup.

The restore utility has regression tests for tampered ciphertext, an incorrect key, malformed HMAC, invalid SQLite output, and overwrite protection.

## Security principles

- Keep API keys, access tokens, and encryption keys in the host's secret manager or GitHub Actions secrets.
- Do not commit `.env` files or secret values.
- Protected API routes must authenticate requests and enforce account/session ownership.
- Treat uploaded documents, web content, and model output as untrusted input.
- Review proposed code and production changes before applying them.
