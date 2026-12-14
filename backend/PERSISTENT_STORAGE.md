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

Connections use a 30-second busy timeout, foreign-key enforcement, and NORMAL synchronous mode. Database initialization enables WAL journaling. Keep the SQLite database and its WAL files together on the same persistent disk; do not put the database on an ephemeral filesystem and do not share one SQLite file across multiple independent service instances.

## Important

Do not change the Render plan or attach a paid disk until the account owner has reviewed and approved the cost. The repository change alone cannot create a disk in the Render account.
