# VERSAL AI persistent storage on Render

## Current safety state

The API uses SQLite. Its database path is controlled by `NEXUS_DB_PATH` and currently defaults to `./nexus_memory.sqlite3`. A path inside the container filesystem is **not** a durable backup and may be lost when Render replaces the instance. The repository's current Render blueprint does not attach a persistent disk.

The API status response reports `storage.persistent_disk_configured`. It is true only when the configured database path is under `/var/data/`; it does not prove that a disk is actually attached or that backups exist.

## Required Render configuration

1. Choose a Render service plan that supports persistent disks and review the current monthly price before applying it.
2. In the Render service settings, attach a persistent disk mounted at `/var/data`.
3. Set the service environment variable `NEXUS_DB_PATH=/var/data/nexus_memory.sqlite3`.
4. Deploy the service and verify the authenticated `GET /v1/status` response reports `storage.persistent_disk_configured: true`.
5. Restart the service and verify chat history, memories, feedback, and learning proposals remain available.
6. Configure a separate, encrypted backup/export process. A persistent disk protects against routine instance replacement, but it is not a backup against deletion, corruption, or account loss.

## SQLite operating settings

Connections use a 30-second busy timeout, foreign-key enforcement, and FULL synchronous mode. Database initialization enables WAL journaling. Keep the SQLite database and its WAL files together on the same persistent disk; do not put the database on an ephemeral filesystem and do not share one SQLite file across multiple independent service instances.

## Important

Do not change the Render plan or attach a paid disk until the account owner has reviewed and approved the cost. The repository change alone cannot create a disk in the Render account.


## Free encrypted backup workflow

The repository includes a GitHub Actions workflow at `.github/workflows/free-database-backup.yml`. It requests a consistent SQLite snapshot from the API, verifies it with SQLite's integrity check, encrypts it with OpenSSL, and stores only the encrypted file as a GitHub Actions artifact. The scheduled run is daily; artifacts are retained for 90 days. This uses the free GitHub Actions allowance, subject to GitHub's usage limits. It is not permanent archival storage.

### One-time setup (no paid services)

1. In Render, open the `nexus-ai-api` service → Environment and add `NEXUS_BACKUP_TOKEN` with a newly generated, long random secret. Save it and redeploy the API. Keep this value private.
2. In GitHub, open the repository → Settings → Secrets and variables → Actions → New repository secret.
3. Add `VERSAL_BACKUP_TOKEN` with the exact same secret value used for `NEXUS_BACKUP_TOKEN`.
4. Add `VERSAL_BACKUP_ENCRYPTION_KEY` with a different, strong random passphrase. Store this passphrase safely outside GitHub; it is required to decrypt backups.
5. Add `VERSAL_API_URL` only if it is not already configured; set it to the base URL of the Render API (without a trailing slash).
6. Run **Actions → VERSAL free encrypted database backup → Run workflow** once and confirm an encrypted artifact is created.

The backup endpoint is separate from the normal app API credential and is disabled until `NEXUS_BACKUP_TOKEN` is configured. Never place either secret in source code, issues, chat messages, or logs.

### Restore

Download an encrypted artifact from the workflow run, then decrypt it locally:

```sh
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in versal-ai-backup.sqlite3.enc -out versal-ai-backup.sqlite3
python -c "import sqlite3; c=sqlite3.connect('versal-ai-backup.sqlite3'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()"
```

The integrity check must print `ok`. Stop writes to the live service before restoring; replace the database only during a controlled maintenance window and preserve a copy of the pre-restore database.

### Limitations

- Backups are encrypted before upload; the workflow never commits the database or plaintext backup to the repository.
- GitHub Actions artifacts expire after 90 days (or earlier if manually deleted). Download important backups before expiry if longer retention is needed.
- The API's current Render filesystem is still ephemeral. This workflow protects against data loss only after the endpoint is deployed and the required secrets are configured.
- The workflow cannot back up data while the Render service is asleep or unreachable; failed runs are visible in the Actions tab.
- No paid Render disk, server, or GPU is created or enabled by these changes.
