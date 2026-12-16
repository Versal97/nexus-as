import os
from dotenv import load_dotenv

load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
API_TOKEN = os.getenv("NEXUS_API_TOKEN", "").strip()
MODEL = os.getenv("NEXUS_MODEL", "gpt-6.3-astra").strip()
DB_PATH = os.getenv("NEXUS_DB_PATH", "./nexus_memory.sqlite3")
TURSO_DATABASE_URL = os.getenv("TURSO_DATABASE_URL", "").strip()
TURSO_AUTH_TOKEN = os.getenv("TURSO_AUTH_TOKEN", "").strip()
ALLOWED_ORIGINS = [
    x.strip()
    for x in os.getenv(
        "NEXUS_ALLOWED_ORIGINS",
        "https://versal97.github.io,https://nexus-ai-iphone.onrender.com",
    ).split(",")
    if x.strip()
]

RUNWAY_API_KEY = os.getenv("RUNWAY_API_KEY", "").strip()
# Keep read-only and write-capable Render credentials separate.
RENDER_API_KEY = os.getenv("RENDER_API_KEY", "").strip()
RENDER_WRITE_API_KEY = os.getenv("RENDER_WRITE_API_KEY", "").strip()

# Dedicated credential for the encrypted off-site backup endpoint.
NEXUS_BACKUP_TOKEN = os.getenv("NEXUS_BACKUP_TOKEN", "").strip()

# Optional, least-privilege GitHub integration for reviewed patch draft PRs.
VERSAL_GITHUB_TOKEN = os.getenv("VERSAL_GITHUB_TOKEN", "").strip()
VERSAL_GITHUB_REPOSITORY = os.getenv("VERSAL_GITHUB_REPOSITORY", "").strip()
VERSAL_GITHUB_BASE_BRANCH = os.getenv("VERSAL_GITHUB_BASE_BRANCH", "main").strip() or "main"

# Account JWT signing uses a dedicated secret when configured; API token is the
# backwards-compatible fallback so existing deployments can enable accounts
# without an immediate environment migration.
VERSAL_AUTH_SECRET = os.getenv("VERSAL_AUTH_SECRET", "").strip()
VERSAL_REGISTRATION_ENABLED = os.getenv("VERSAL_REGISTRATION_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}


# SMTP delivery for one-time account password recovery links.
VERSAL_SMTP_HOST = os.getenv("VERSAL_SMTP_HOST", "").strip()
VERSAL_SMTP_PORT = int(os.getenv("VERSAL_SMTP_PORT", "587"))
VERSAL_SMTP_USERNAME = os.getenv("VERSAL_SMTP_USERNAME", "").strip()
VERSAL_SMTP_PASSWORD = os.getenv("VERSAL_SMTP_PASSWORD", "").strip()
VERSAL_SMTP_FROM = os.getenv("VERSAL_SMTP_FROM", "").strip()
VERSAL_SMTP_USE_SSL = os.getenv("VERSAL_SMTP_USE_SSL", "false").strip().lower() in {"1", "true", "yes", "on"}
VERSAL_PASSWORD_RESET_URL = os.getenv(
    "VERSAL_PASSWORD_RESET_URL",
    "https://versal97.github.io/nexus-as/"
).strip()
