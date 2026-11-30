"""Container entry point: make sure a private signing secret exists, then start the API."""
import os
import secrets
import sys
from pathlib import Path

PLACEHOLDERS = {"", "change-me-to-a-long-random-string", "dev-only-insecure-secret"}

if os.environ.get("APP_SECRET", "") in PLACEHOLDERS:
    secret_file = Path(os.environ.get("SECRET_FILE", "/data/.app_secret"))
    if not secret_file.exists():
        secret_file.write_text(secrets.token_urlsafe(48))
        secret_file.chmod(0o600)
    os.environ["APP_SECRET"] = secret_file.read_text().strip()

os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "app.main:app",
                          "--host", "0.0.0.0", "--port", os.environ.get("PORT", "8000")])
