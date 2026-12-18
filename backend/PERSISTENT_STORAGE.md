# VERSAL AI persistent storage and free backups

## Verified runtime storage

The live Render runtime smoke test on 2026-12-18 reported `storage.engine: "turso"` and `storage.cloud_configured: true`. This means the deployed API was using the configured Turso cloud database at the time of that check. It does not prove the account's future plan, quotas, or retention policy; review those in the provider dashboard and do not upgrade to a paid plan.

The API can also use SQLite. Its path is controlled by `NEXUS_DB_PATH` and defaults to `./nexus_memory.sqlite3`. A path inside a container filesystem is ephemeral and may be lost when Render replaces the instance. The status field `storage.persistent_disk_configured` only describes whether a SQLite path is under `/var/data/`; it does not prove that a disk is attached.

## No-paid-service policy

Do not change the Render plan, add a paid disk, enable paid database features, or provision paid servers or GPUs. If the free database quota is reached, stop and ask the account owner before any upgrade. The repository changes cannot modify billing or provider account settings.

## Free encrypted backup workflow

The repository includes `.github/workflows/free-database-backup.yml`. It requests a consistent database snapshot from the authenticated API endpoint, checks SQLite integrity, encrypts the snapshot with OpenSSL AES-256-CBC using PBKDF2-SHA256 (200,000 iterations), and creates a separate HMAC-SHA256 authentication tag over the ciphertext using an independently derived key. Only the encrypted file and its authentication tag are uploaded as a GitHub Actions artifact. The workflow runs daily and artifacts are retained for 90 days, subject to GitHub's free Actions allowance and artifact limits. This is not permanent archival storage.

### One-time secret setup

1. In the Render service environment, set `NEXUS_BACKUP_TOKEN` to a newly generated, long random secret, then redeploy. Keep it private.
2. In GitHub repository Settings → Secrets and variables → Actions, add `VERSAL_BACKUP_TOKEN` with the exact same value.
3. Add `VERSAL_BACKUP_ENCRYPTION_KEY` with a different, strong random passphrase. Store it safely outside GitHub; it is required to verify and decrypt backups.
4. Add `VERSAL_API_URL` with the base URL of the Render API (without a trailing slash), if it is not already configured.
5. Run **Actions → VERSAL free encrypted database backup → Run workflow** once and confirm that both the `.enc` and `.enc.hmac` files appear in the artifact.

The endpoint is disabled until `NEXUS_BACKUP_TOKEN` is configured. The Render token and GitHub token secret must match. Never place secrets in source code, issues, chat messages, or logs. I cannot inspect secret values and will not ask you to send them.

### Verify and restore

Download both files from the same workflow artifact. Verify the HMAC before decrypting; do not decrypt a backup whose authentication check fails.

Save this as `verify_backup.py` beside the downloaded files and run it with the passphrase in the environment:

```python
import hashlib, hmac, os
from pathlib import Path

ciphertext = Path("versal-ai-backup.sqlite3.enc").read_bytes()
if len(ciphertext) < 16 or ciphertext[:8] != b"Salted__":
    raise SystemExit("Invalid encrypted backup format")
salt = ciphertext[8:16]
key = hashlib.pbkdf2_hmac(
    "sha256",
    os.environ["VERSAL_BACKUP_ENCRYPTION_KEY"].encode("utf-8"),
    b"VERSAL-BACKUP-HMAC-v1" + salt,
    200000,
    dklen=32,
)
expected = Path("versal-ai-backup.sqlite3.enc.hmac").read_text(encoding="ascii").strip()
actual = hmac.new(key, ciphertext, hashlib.sha256).hexdigest()
if not hmac.compare_digest(expected, actual):
    raise SystemExit("Backup authentication FAILED; do not restore")
print("Backup authentication: OK")
```

Then decrypt:

```sh
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -md sha256 \
  -in versal-ai-backup.sqlite3.enc \
  -out versal-ai-backup.sqlite3 \
  -pass env:VERSAL_BACKUP_ENCRYPTION_KEY
python -c "import sqlite3; c=sqlite3.connect('versal-ai-backup.sqlite3'); print(c.execute('PRAGMA integrity_check').fetchone()[0]); c.close()"
```

The SQLite integrity check must print `ok`. Stop writes to the live service before restoring; restore only during a controlled maintenance window and preserve a copy of the pre-restore database.

### Limitations

- Backups are uploaded only after encryption and authentication-tag generation; plaintext is removed from the workflow workspace before artifact upload.
- Artifacts expire after 90 days (or earlier if manually deleted). Download important backups before expiry if longer retention is needed.
- The backup workflow does not run successfully until the three GitHub Actions secrets are configured and the Render backup token is deployed.
- The workflow cannot back up data while the API is unreachable; failed runs are visible in Actions.
- A successful runtime storage check does not guarantee that the current provider plan has unlimited retention or that its free quota will never be exceeded.
- No paid Render disk, plan, server, GPU, or third-party service is created or enabled by these changes.
