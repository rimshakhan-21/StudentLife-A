import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _secret_key():
    key = os.getenv("SECRET_KEY", "").strip()
    if key and not key.startswith("your_"):
        return key
    path = BASE_DIR / "instance" / "secret_key"
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


class Config:
    SECRET_KEY = _secret_key()
    DATABASE = os.getenv("DATABASE_PATH") or str(BASE_DIR / "instance" / "studentlife.db")
    UPLOAD_FOLDER = str(BASE_DIR / "uploads")
    MAX_UPLOAD_MB = 15
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    MAX_AI_SOURCE_CHARS = 60000
    CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", "5000"))
    DEBUG = os.getenv("FLASK_DEBUG", "1") == "1"
